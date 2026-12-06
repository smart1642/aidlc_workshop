"""P05 · Q08: KB `rqa-kb-main`, Glue abox-load / curated-build, `rqa-ingest` and their roles
(13-infra-security-ops.md 3.3 · 3.5 · 4 · 5.1, 07-parse-ingest-kb.md 8 · 9 · 12 · 16)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from conftest import Synth

from rqa_cdk.config import ContextError
from rqa_cdk.constructs import kb as kb_construct
from rqa_cdk.constructs import roles
from rqa_cdk.constructs.sfn_ingest import ASL_FILE, SUBSTITUTIONS, definition
from rqa_cdk.models import embedding
from rqa_cdk.stacks import ingest


def _one(s: Synth, stack: str, type_: str) -> dict[str, Any]:
    (res,) = s.resources(stack, type_).values()
    return dict(res["Properties"])


def _role(s: Synth, stack: str, name: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    res = s.resources(stack)
    (logical_id,) = [
        k
        for k, v in res.items()
        if v["Type"] == "AWS::IAM::Role" and v["Properties"].get("RoleName") == name
    ]
    statements: list[dict[str, Any]] = []
    for v in res.values():
        if v["Type"] == "AWS::IAM::Policy" and {"Ref": logical_id} in v["Properties"]["Roles"]:
            statements += v["Properties"]["PolicyDocument"]["Statement"]
    return res[logical_id]["Properties"], statements


def _actions(statements: list[dict[str, Any]]) -> set[str]:
    out: set[str] = set()
    for st in statements:
        a = st["Action"]
        out |= set(a if isinstance(a, list) else [a])
    return out


# --- KB (RqaData) ---------------------------------------------------------------------------------


def test_kb_on_aurora_with_titan_v2(dev: Synth) -> None:
    props = _one(dev, "RqaData", "AWS::Bedrock::KnowledgeBase")
    assert props["Name"] == "rqa-kb-main"
    vector = props["KnowledgeBaseConfiguration"]["VectorKnowledgeBaseConfiguration"]
    model_id, dims = embedding()
    assert model_id == "amazon.titan-embed-text-v2:0"
    assert dims == 1024
    assert model_id in json.dumps(vector["EmbeddingModelArn"])
    rds = props["StorageConfiguration"]["RdsConfiguration"]
    assert props["StorageConfiguration"]["Type"] == "RDS"
    assert rds["DatabaseName"] == "rqa"
    assert rds["TableName"] == kb_construct.VECTOR_TABLE
    assert rds["FieldMapping"]["MetadataField"] == "metadata"


def test_kb_data_source_is_curated_kb_only(dev: Synth) -> None:
    props = _one(dev, "RqaData", "AWS::Bedrock::DataSource")
    assert props["Name"] == "rqa-kb-main-curated"
    assert props["DataDeletionPolicy"] == "RETAIN"
    s3cfg = props["DataSourceConfiguration"]["S3Configuration"]
    assert s3cfg["InclusionPrefixes"] == ["curated/kb/"]
    chunking = props["VectorIngestionConfiguration"]["ChunkingConfiguration"]
    assert chunking["ChunkingStrategy"] == "NONE"


def test_kb_waits_for_ddl(dev: Synth) -> None:
    res = dev.resources("RqaData")
    (kb_id,) = [k for k, v in res.items() if v["Type"] == "AWS::Bedrock::KnowledgeBase"]
    deps = res[kb_id].get("DependsOn", [])
    assert any(d.startswith("AuroraDdl") for d in deps), deps


def test_kb_role_trust_and_permissions(dev: Synth) -> None:
    props, statements = _role(dev, "RqaData", roles.KB_MAIN_ROLE)
    (trust,) = props["AssumeRolePolicyDocument"]["Statement"]
    assert trust["Principal"] == {"Service": "bedrock.amazonaws.com"}
    assert "aws:SourceAccount" in trust["Condition"]["StringEquals"]
    assert "aws:SourceArn" in trust["Condition"]["ArnLike"]
    assert _actions(statements) >= {
        "s3:GetObject",
        "s3:ListBucket",
        "bedrock:InvokeModel",
        "rds-data:ExecuteStatement",
        "secretsmanager:GetSecretValue",
    }
    assert "s3:PutObject" not in _actions(statements)


def test_kb_off_without_feature(synth) -> None:  # type: ignore[no-untyped-def]
    s = synth(
        features="-kb_main,-ingest_sfn,-runtime,-web_api,-rerank,-guardrails,-memory,"
        "-tool_lambdas,-gateway,-policy"
    )
    s.template("RqaData").resource_count_is("AWS::Bedrock::KnowledgeBase", 0)
    assert "/rqa/infra/kb_id" not in json.dumps(s.raw("RqaData"))


# --- Glue abox-load / curated-build ---------------------------------------------------------------


def _glue_jobs(s: Synth) -> dict[str, dict[str, Any]]:
    return {
        r["Properties"]["Name"]: dict(r["Properties"])
        for r in s.resources("RqaIngest", "AWS::Glue::Job").values()
    }


def test_glue_jobs_python_shell(dev: Synth) -> None:
    """Q08 (07 16, D-129): `rqa-load` is split into jobs on the same script and bundle; Q10 U3
    adds kg-propose (08 9)."""
    jobs = _glue_jobs(dev)
    assert set(jobs) == {"rqa-glue-abox-load", "rqa-glue-curated-build", "rqa-glue-kg-propose"}
    for name, stage, timeout in (
        ("rqa-glue-kg-propose", "propose", 30),
        ("rqa-glue-abox-load", "abox", 45),
        ("rqa-glue-curated-build", "curated", 15),
    ):
        props = jobs[name]
        assert props["Command"]["Name"] == "pythonshell"
        assert props["Command"]["PythonVersion"] == "3.9"
        assert "glue-assets/load/load.py" in json.dumps(props["Command"]["ScriptLocation"])
        assert props["MaxCapacity"] <= 1
        assert props["ExecutionProperty"] == {"MaxConcurrentRuns": 1}
        assert props["Timeout"] == timeout
        args = props["DefaultArguments"]
        assert args["--stage"] == stage
        assert "glue-assets/load/rqa_glue.zip" in json.dumps(args["--extra-py-files"])
        assert "pydantic==" in args["--additional-python-modules"]
        assert args["--kb_prefix"] == "curated/kb/"
        assert args["--dry_run"] == "false"
        assert "Secretrqaetl" in json.dumps(args["--secret_arn"])
    a, c = (jobs[n]["DefaultArguments"] for n in ("rqa-glue-abox-load", "rqa-glue-curated-build"))
    assert {k: v for k, v in a.items() if k != "--stage"} == {
        k: v for k, v in c.items() if k != "--stage"
    }
    p = jobs["rqa-glue-kg-propose"]["DefaultArguments"]
    assert p["--doc_ids"] == ""  # D-103: no document until people name the sample
    assert {k: v for k, v in p.items() if k not in ("--stage", "--doc_ids")} == {
        k: v for k, v in a.items() if k != "--stage"
    }
    # the stage names are the ones glue/load.py accepts
    from glue.load import STAGES

    assert set(ingest.GLUE_JOBS) <= set(STAGES)


def test_glue_assets_go_to_the_data_bucket(dev: Synth) -> None:
    (dep,) = dev.resources("RqaIngest", "Custom::CDKBucketDeployment").values()
    assert dep["Properties"]["DestinationBucketKeyPrefix"] == "glue-assets/load/"
    assert "DataBucket" in json.dumps(dep["Properties"]["DestinationBucketName"])


def test_glue_role(dev: Synth) -> None:
    props, statements = _role(dev, "RqaIngest", roles.GLUE_ROLE)
    assert props["AssumeRolePolicyDocument"]["Statement"][0]["Principal"] == {
        "Service": "glue.amazonaws.com"
    }
    assert "ManagedPolicyArns" not in props  # no AWSGlueServiceRole
    actions = _actions(statements)
    assert actions >= {
        "s3:GetObject",
        "s3:PutObject",
        "s3:DeleteObject",
        "dynamodb:UpdateItem",
        "rds-data:ExecuteStatement",
        "secretsmanager:GetSecretValue",
        "logs:PutLogEvents",
    }
    # Q10 U3: kg-propose calls kg_propose (Haiku) and kg_verify (Sonnet) only
    assert actions >= {"bedrock:InvokeModel", "ssm:GetParameter"}
    text = json.dumps(statements)
    for part in ("rqa/models/kg_propose", "rqa/models/kg_verify", "haiku", "sonnet"):
        assert part in text, part
    for absent in ("opus", "rqa/models/compare", "rqa/models/compose"):
        assert absent not in text, absent
    (listing,) = [st for st in statements if st["Action"] == "s3:ListBucket"]
    assert "staging/change/*" in listing["Condition"]["StringLike"]["s3:prefix"]
    assert "kg/staging/*" in listing["Condition"]["StringLike"]["s3:prefix"]
    assert "staging/crawl/*" in listing["Condition"]["StringLike"]["s3:prefix"]  # Q15 (D-170)
    (delete,) = [st for st in statements if st["Action"] == "s3:DeleteObject"]
    assert "curated/kb/*" in json.dumps(delete["Resource"])


def test_missing_glue_bundle_stops_synth(tmp_path: Path) -> None:
    with pytest.raises(ContextError, match="make build-lambdas"):
        ingest.read_glue_bundle(tmp_path)
    (tmp_path / "glue.json").write_text(
        json.dumps({"script": "load.py", "extra_py_files": ["rqa_glue.zip"]})
    )
    (tmp_path / "load.py").write_text("")
    with pytest.raises(ContextError, match=r"rqa_glue\.zip"):
        ingest.read_glue_bundle(tmp_path)


def test_missing_manifest_bundle_stops_synth(tmp_path: Path) -> None:
    with pytest.raises(ContextError, match="make build-lambdas"):
        ingest.check_manifest_bundle(tmp_path)
    with pytest.raises(ContextError, match="compare Lambda bundle"):
        ingest.check_compare_bundle(tmp_path)


# --- rqa-ingest -----------------------------------------------------------------------------------


def _ingest_machine(s: Synth) -> dict[str, Any]:
    machines = s.resources("RqaIngest", "AWS::StepFunctions::StateMachine").values()
    (props,) = [
        m["Properties"] for m in machines if m["Properties"]["StateMachineName"] == "rqa-ingest"
    ]
    return dict(props)


def test_ingest_state_machine(synth) -> None:  # type: ignore[no-untyped-def]
    s = synth(map_concurrency="2")
    props = _ingest_machine(s)
    assert set(props["DefinitionSubstitutions"]) == set(SUBSTITUTIONS)
    subs = props["DefinitionSubstitutions"]
    assert subs["AboxJobName"] == "rqa-glue-abox-load"
    assert subs["KgProposeJobName"] == "rqa-glue-kg-propose"
    assert subs["CuratedJobName"] == "rqa-glue-curated-build"
    assert "Compare" in json.dumps(subs["CompareFunctionArn"])
    text = json.dumps(props["DefinitionString"])
    assert '\\"MaxConcurrency\\":2' in text
    states = json.loads(definition(2))["States"]
    assert states["MapA"]["MaxConcurrency"] == 2
    assert states["MapB"]["MaxConcurrency"] == 2
    asl = json.loads(ASL_FILE.read_text(encoding="utf-8"))
    assert asl["States"]["MapA"]["ItemProcessor"]["States"]["DocQueue"]["MaxConcurrency"] == 1


def test_definition_rejects_zero_concurrency() -> None:
    with pytest.raises(ValueError, match="map_concurrency"):
        definition(0)


def test_ingest_lambdas(dev: Synth) -> None:
    fns = {
        r["Properties"].get("FunctionName"): r["Properties"]
        for r in dev.resources("RqaIngest", "AWS::Lambda::Function").values()
    }
    manifest = fns["rqa-manifest-lambda"]
    assert manifest["Handler"] == "ingest.manifest.handler.handler"
    assert manifest["Architectures"] == ["arm64"]
    parse = fns["rqa-parse-lambda"]
    assert parse["PackageType"] == "Image"
    assert parse["Architectures"] == ["arm64"]
    assert parse["MemorySize"] == 3008
    assert parse["Timeout"] == 900
    assert parse["EphemeralStorage"] == {"Size": 4096}
    compare = fns["rqa-compare-lambda"]
    assert compare["Handler"] == "ingest.compare.handler.handler"
    assert compare["Runtime"] == "python3.12"
    assert compare["Architectures"] == ["arm64"]
    assert compare["Timeout"] == 900
    assert compare["Role"] == parse["Role"]  # 13 3.5: Map B runs on rqa-parse-lambda


def test_ingest_roles(dev: Synth) -> None:
    _, manifest = _role(dev, "RqaIngest", roles.MANIFEST_LAMBDA_ROLE)
    assert _actions(manifest) == {
        "s3:GetObject",
        "dynamodb:GetItem",  # Q09: invalidation targets
        "dynamodb:Query",
        "kms:Decrypt",
        "logs:CreateLogStream",
        "logs:PutLogEvents",
    }
    _, parse = _role(dev, "RqaIngest", roles.PARSE_LAMBDA_ROLE)
    assert "s3:DeleteObject" not in _actions(parse)
    assert "dynamodb:PutItem" not in _actions(parse)
    assert "rds-data:ExecuteStatement" not in _actions(parse)
    assert _actions(parse) >= {"bedrock:InvokeModel", "ssm:GetParameter"}
    text = json.dumps(parse)
    for part in ("staging/parse/*", "staging/change/*", "rqa/models/compare", "haiku"):
        assert part in text, part
    assert "opus" not in text
    _, sfn = _role(dev, "RqaIngest", roles.INGEST_SFN_ROLE)
    assert _actions(sfn) >= {
        "lambda:InvokeFunction",
        "glue:StartJobRun",
        "glue:GetJobRun",
        "bedrock:StartIngestionJob",
        "bedrock:GetIngestionJob",
        "dynamodb:PutItem",
        "dynamodb:DeleteItem",
        *roles.TEXTRACT_ACTIONS,
    }
    text = json.dumps(sfn)
    assert "job/rqa-glue-abox-load" in text
    assert "job/rqa-glue-curated-build" in text
    assert "job/rqa-glue-kg-propose" in text
    assert "rqa-load" not in text
    textract = [st for st in sfn if "textract:StartDocumentAnalysis" in st["Action"]]
    assert len(textract) == 1
    assert textract[0]["Resource"] == "*"
    assert "textract:AnalyzeDocument" not in _actions(sfn)  # async only (Q06)


def test_ingest_needs_glue_and_kb(synth) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(Exception, match="needs feature glue_load"):
        synth(phase="1", features="-glue_load")
    with pytest.raises(Exception, match="glue_split"):  # phase 2: Glue split needs the load job
        synth(features="-glue_load")
    with pytest.raises(Exception, match="kb_main"):
        synth(features="-kb_main")


def test_models_file_errors(tmp_path: Path) -> None:
    from rqa_cdk import models

    bad = tmp_path / "models.yaml"
    bad.write_text("- a\n- b\n")
    with pytest.raises(ContextError, match="mapping"):
        models.load_models(bad)
    bad.write_text("kb_embedding:\n  model_id: x\n  dimensions: 0\n")
    with pytest.raises(ContextError, match="kb_embedding"):
        models.embedding(bad)
    bad.write_text("other: {}\n")
    with pytest.raises(ContextError, match="kb_embedding"):
        models.embedding(bad)


def test_node_model_ids(tmp_path: Path) -> None:
    from rqa_cdk import models

    assert models.node_model_ids(["compare"]) == ["global.anthropic.claude-haiku-5-5"]
    f = tmp_path / "models.yaml"
    f.write_text(
        "nodes:\n  a: {model_id: bedrock/x.m}\n  b: {model_id: bedrock/x.m}\n"
        "  c: {model_id: bedrock/y.m}\nallowed: [bedrock/x.m]\n"
    )
    assert models.node_model_ids(["a", "b"], f) == ["x.m"]  # one entry per model
    with pytest.raises(ContextError, match="node c"):
        models.node_model_ids(["c"], f)  # not in allowed[]
    with pytest.raises(ContextError, match="node d"):
        models.node_model_ids(["d"], f)
