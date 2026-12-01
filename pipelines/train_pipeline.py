"""Kubeflow Pipelines v2 training pipeline for Vertex AI Pipelines.

features -> train -> out-of-time gate -> contract check -> register. Each step runs in the runway image, so the
pipeline uses the same feature definitions and contract code as the lab and the serving service.
Compile:  python pipelines/train_pipeline.py  (writes pipelines/train_pipeline.yaml)
"""

from pathlib import Path

from kfp import compiler, dsl

IMAGE = "europe-west1-docker.pkg.dev/PROJECT/runway/runway:latest"


@dsl.component(base_image=IMAGE)
def build_features(project: str, table: str, start_ts: int, end_ts: int, features: dsl.Output[dsl.Dataset]) -> None:
    """Reads payment events from BigQuery and computes features with runway.core.features.offline (one definition)."""
    import numpy as np
    from google.cloud import bigquery

    from runway.core.features import Events, offline

    q = f"SELECT * FROM `{table}` WHERE ts >= {start_ts} AND ts < {end_ts} ORDER BY ts"
    df = bigquery.Client(project=project).query(q).to_dataframe()
    e = Events(**{c: df[c].to_numpy() for c in Events.__dataclass_fields__})
    np.savez(features.path, x=offline(e), y=df["label"].to_numpy(), ts=df["ts"].to_numpy())


@dsl.component(base_image=IMAGE)
def train(features: dsl.Input[dsl.Dataset], kind: str, trees: int, leaves: int, decline_rate: float, model: dsl.Output[dsl.Model]) -> None:
    """Trains on everything except the most recent week; that week is kept for the out-of-time gate."""
    import pickle

    import lightgbm as lgb
    import numpy as np
    import pandas as pd
    import xgboost as xgb

    from runway.core.features import FEATURE_VERSION, FEATURES
    from runway.core.models import TreeModel
    from runway.core.registry import ModelVersion, snapshot_hash

    d = np.load(features.path + ".npz")
    tr = d["ts"] < d["ts"].max() - 7 * 86400
    x = pd.DataFrame(d["x"][tr], columns=list(FEATURES))
    y = d["y"][tr]
    est = (lgb.LGBMClassifier(n_estimators=trees, num_leaves=leaves, learning_rate=0.05, verbose=-1) if kind == "lightgbm"
           else xgb.XGBClassifier(n_estimators=trees, max_leaves=leaves, tree_method="hist", learning_rate=0.05)).fit(x, y)
    tm = TreeModel(est)
    thr = float(np.quantile(tm.predict(x.to_numpy()), 1 - decline_rate))
    mv = ModelVersion("card-fraud", 0, kind, FEATURES, FEATURE_VERSION, thr, tm, trees=trees, leaves=leaves,
                      lineage={"training_data": snapshot_hash(x.to_numpy(), y, features.uri)})
    with open(model.path, "wb") as f:
        pickle.dump(mv, f)


@dsl.component(base_image=IMAGE)
def out_of_time_gate(features: dsl.Input[dsl.Dataset], model: dsl.Input[dsl.Model], production_auc: float, min_gain: float) -> float:
    """Scores the held-back most recent week. Fails the run if the candidate is clearly worse than production."""
    import pickle

    import numpy as np
    from sklearn.metrics import roc_auc_score

    d = np.load(features.path + ".npz")
    hold = d["ts"] >= d["ts"].max() - 7 * 86400
    with open(model.path, "rb") as f:
        m = pickle.load(f)
    auc = float(roc_auc_score(d["y"][hold], m.model.predict(d["x"][hold])))
    if auc - production_auc < min_gain:
        raise RuntimeError(f"out-of-time AUC {auc:.4f} vs production {production_auc:.4f}")
    return auc


@dsl.component(base_image=IMAGE)
def contract_check(model: dsl.Input[dsl.Model], p99_slo_ms: float) -> None:
    """Inputs served online at this version, trained order matches metadata, fits the latency budget."""
    import pickle

    from runway.core.contracts import check
    from runway.core.features import FEATURE_VERSION, FEATURES

    with open(model.path, "rb") as f:
        m = pickle.load(f)
    problems = check(m, FEATURES, FEATURE_VERSION, p99_slo_ms)
    if problems:
        raise RuntimeError("; ".join(problems))


@dsl.component(base_image=IMAGE)
def register(model: dsl.Input[dsl.Model], auc: float, tracking_uri: str, name: str) -> str:
    """Logs to MLflow and registers the version at stage 'shadow'; promotion happens in the serving rollout."""
    import pickle

    import mlflow

    mlflow.set_tracking_uri(tracking_uri)
    with open(model.path, "rb") as f:
        m = pickle.load(f)
    with mlflow.start_run(run_name=f"{name}-{m.kind}"):
        mlflow.log_params({"kind": m.kind, "trees": m.trees, "leaves": m.leaves, "feature_version": m.feature_version})
        mlflow.log_metric("oot_auc", auc)
        mlflow.log_artifact(model.path, "model")
        uri = mlflow.get_artifact_uri("model")
    v = mlflow.register_model(uri, name)
    mlflow.MlflowClient().set_model_version_tag(name, v.version, "stage", "shadow")
    return str(v.version)


@dsl.pipeline(name="card-fraud-train", description="Features, train, out-of-time gate, contract check, register")
def card_fraud_train(project: str, table: str, start_ts: int, end_ts: int, production_auc: float, tracking_uri: str,
                     kind: str = "lightgbm", trees: int = 300, leaves: int = 31, decline_rate: float = 0.02,
                     min_gain: float = -0.002, p99_slo_ms: float = 30.0) -> None:
    f = build_features(project=project, table=table, start_ts=start_ts, end_ts=end_ts).set_cpu_limit("4").set_memory_limit("16G")
    m = train(features=f.outputs["features"], kind=kind, trees=trees, leaves=leaves, decline_rate=decline_rate).set_cpu_limit("8").set_memory_limit("32G")
    g = out_of_time_gate(features=f.outputs["features"], model=m.outputs["model"], production_auc=production_auc, min_gain=min_gain)
    c = contract_check(model=m.outputs["model"], p99_slo_ms=p99_slo_ms).after(g)
    register(model=m.outputs["model"], auc=g.output, tracking_uri=tracking_uri, name="card-fraud").after(c)


if __name__ == "__main__":
    out = Path(__file__).with_suffix(".yaml")
    compiler.Compiler().compile(card_fraud_train, str(out))
    print(f"compiled {out.name}")
