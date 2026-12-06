"""Names (03-architecture.md 4.1) and tags: project=rqa on every taggable resource."""

from __future__ import annotations

import pytest
from conftest import ACCOUNT, GITHUB_REPO, Synth

from rqa_cdk import naming
from rqa_cdk.config import Ctx

STACKS = ("RqaSecurity", "RqaNetwork", "RqaData")
LAYER = {"RqaSecurity": "common", "RqaNetwork": "common", "RqaData": "data"}


def test_name_rules() -> None:
    c = Ctx.from_mapping(
        {"account": ACCOUNT, "allowed_accounts": ACCOUNT, "github_repo": GITHUB_REPO}
    )
    assert naming.name("aurora", "ddl") == "rqa-aurora-ddl"
    assert naming.bucket(c, "data") == "rqa-data-" + ACCOUNT
    assert naming.secret("aurora-etl") == "rqa/aurora-etl"
    assert naming.ssm_infra("RQA_DATA_BUCKET") == "/rqa/infra/data_bucket"
    assert naming.DATA_KEY_ALIAS == "alias/rqa-data"
    assert list(naming.DB_USERS) == [
        "rqa_kb",
        "rqa_etl",
        "rqa_app",
        "rqa_logwriter",
        "rqa_readonly",
    ]


@pytest.mark.parametrize("bad", ["Data", "data_bucket", "-x", "x-", ""])
def test_name_rejects_bad_parts(bad: str) -> None:
    with pytest.raises(ValueError, match="lower case"):
        naming.name(bad)
    with pytest.raises(ValueError, match="lower case"):
        naming.secret(bad)


def _tags(props: dict) -> dict[str, str]:
    tags = props.get("Tags")
    if isinstance(tags, dict):  # SSM parameters take a map
        return tags
    return {t["Key"]: t["Value"] for t in tags or [] if isinstance(t, dict) and "Key" in t}


@pytest.mark.parametrize("stack_id", STACKS)
def test_every_taggable_resource_has_project_env_layer(dev: Synth, stack_id: str) -> None:
    tagged = 0
    for logical_id, res in dev.resources(stack_id).items():
        props = res.get("Properties", {})
        if "Tags" not in props:
            continue
        tags = _tags(props)
        assert tags.get("project") == "rqa", logical_id
        assert tags.get("env") == "dev", logical_id
        assert tags.get("layer") == LAYER[stack_id], logical_id
        tagged += 1
    assert tagged > 0


CDK_INTERNAL = ("CustomS3AutoDeleteObjectsCustomResourceProvider",)


def test_main_resources_carry_tags(dev: Synth) -> None:
    must = {
        "RqaSecurity": ["AWS::S3::Bucket", "AWS::CloudTrail::Trail"],
        "RqaNetwork": ["AWS::EC2::VPC", "AWS::EC2::Subnet", "AWS::EC2::SecurityGroup"],
        "RqaData": [
            "AWS::KMS::Key",
            "AWS::S3::Bucket",
            "AWS::DynamoDB::Table",
            "AWS::RDS::DBCluster",
            "AWS::SecretsManager::Secret",
            "AWS::Lambda::Function",
            "AWS::IAM::Role",
            "AWS::SSM::Parameter",
        ],
    }
    for stack_id, types in must.items():
        for type_ in types:
            found = dev.resources(stack_id, type_)
            assert found, type_
            for logical_id, res in found.items():
                if logical_id.startswith(CDK_INTERNAL):
                    continue  # CfnResource of a CDK custom resource provider: no Tags support
                assert _tags(res["Properties"]).get("project") == "rqa", logical_id
