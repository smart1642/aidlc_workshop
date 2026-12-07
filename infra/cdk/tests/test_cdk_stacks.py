"""Base invariants of RqaSecurity · RqaNetwork · RqaData (14-delivery-plan.md 4.2, 15 4.9)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from aws_cdk.assertions import Match
from conftest import ACCOUNT, OTHER_ACCOUNT, Synth

from rqa_cdk.config import ContextError
from rqa_cdk.ddl.migrate import folder_hash

REPO = Path(__file__).resolve().parents[3]


def test_seven_stacks(dev: Synth) -> None:
    # P01: Security · Network · Data; P02 adds RqaIngest, P06 RqaAgent, P07 RqaWeb,
    # Q18 RqaObservability (13 1.2)
    assert dev.stack_ids() == [
        "RqaAgent",
        "RqaData",
        "RqaIngest",
        "RqaNetwork",
        "RqaObservability",
        "RqaSecurity",
        "RqaWeb",
    ]
    out = Path(dev.assembly.directory)
    assert sorted(p.name for p in out.glob("*.template.json")) == [
        "RqaAgent.template.json",
        "RqaData.template.json",
        "RqaIngest.template.json",
        "RqaNetwork.template.json",
        "RqaObservability.template.json",
        "RqaSecurity.template.json",
        "RqaWeb.template.json",
    ]


def test_account_outside_allowed_fails_synth(synth) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(ContextError, match="allowed_accounts"):
        synth(allowed_accounts=OTHER_ACCOUNT)
    with pytest.raises(ContextError, match="account"):
        synth(account=None)


def test_no_lookup_needed(dev: Synth) -> None:
    manifest = json.loads((Path(dev.assembly.directory) / "manifest.json").read_text())
    assert not manifest.get("missing"), manifest.get("missing")


def test_network_has_no_nat_igw_public_or_interface_endpoint(dev: Synth) -> None:
    t = dev.template("RqaNetwork")
    t.resource_count_is("AWS::EC2::NatGateway", 0)
    t.resource_count_is("AWS::EC2::InternetGateway", 0)
    t.resource_count_is("AWS::EC2::VPCGatewayAttachment", 0)
    t.resource_count_is("AWS::EC2::EIP", 0)
    t.resource_count_is("AWS::EC2::Subnet", 2)
    t.has_resource_properties(
        "AWS::EC2::VPC", {"CidrBlock": "10.20.0.0/16", "EnableDnsHostnames": True}
    )
    subnets = dev.resources("RqaNetwork", "AWS::EC2::Subnet").values()
    assert sorted(s["Properties"]["CidrBlock"] for s in subnets) == [
        "10.20.20.0/24",
        "10.20.21.0/24",
    ]
    assert sorted(s["Properties"]["AvailabilityZone"] for s in subnets) == [
        "ap-northeast-2a",
        "ap-northeast-2c",
    ]
    assert all(s["Properties"]["MapPublicIpOnLaunch"] is False for s in subnets)
    endpoints = dev.resources("RqaNetwork", "AWS::EC2::VPCEndpoint").values()
    assert [e["Properties"].get("VpcEndpointType", "Gateway") for e in endpoints] == ["Gateway"]
    t.resource_count_is("AWS::EC2::FlowLog", 0)
    routes = dev.resources("RqaNetwork", "AWS::EC2::Route")
    assert routes == {}  # no route to anything outside the VPC


def test_aurora_security_group_has_no_rules(dev: Synth) -> None:
    (sg,) = [
        r["Properties"]
        for r in dev.resources("RqaNetwork", "AWS::EC2::SecurityGroup").values()
        if r["Properties"].get("GroupName") == "rqa-aurora"
    ]
    assert "SecurityGroupIngress" not in sg
    # CDK's placeholder egress (255.255.255.255/32, icmp 252) means "no outbound".
    assert [e["CidrIp"] for e in sg["SecurityGroupEgress"]] == ["255.255.255.255/32"]
    dev.template("RqaData").resource_count_is("AWS::EC2::SecurityGroupIngress", 0)


def test_aurora_serverless_v2_min_zero_with_data_api(dev: Synth) -> None:
    t = dev.template("RqaData")
    t.resource_count_is("AWS::RDS::DBCluster", 1)
    t.has_resource_properties(
        "AWS::RDS::DBCluster",
        {
            "DBClusterIdentifier": "rqa-aurora",
            "Engine": "aurora-postgresql",
            "EngineVersion": "16.6",
            "DatabaseName": "rqa",
            "EnableHttpEndpoint": True,
            "StorageEncrypted": True,
            "ManageMasterUserPassword": True,
            "ServerlessV2ScalingConfiguration": {
                "MinCapacity": 0,
                "MaxCapacity": 4,
                "SecondsUntilAutoPause": 300,
            },
            "BackupRetentionPeriod": 1,
            "DeletionProtection": False,
        },
    )
    t.has_resource_properties(
        "AWS::RDS::DBInstance", {"DBInstanceClass": "db.serverless", "PubliclyAccessible": False}
    )
    t.resource_count_is("AWS::RDS::DBInstance", 1)
    t.has_resource("AWS::RDS::DBCluster", {"DeletionPolicy": "Delete"})


def test_data_bucket_blocks_public_and_encrypts(dev: Synth) -> None:
    t = dev.template("RqaData")
    t.has_resource_properties(
        "AWS::S3::Bucket",
        {
            "BucketName": "rqa-data-" + ACCOUNT,
            "PublicAccessBlockConfiguration": {
                "BlockPublicAcls": True,
                "BlockPublicPolicy": True,
                "IgnorePublicAcls": True,
                "RestrictPublicBuckets": True,
            },
            "BucketEncryption": {
                "ServerSideEncryptionConfiguration": [
                    {
                        "BucketKeyEnabled": True,
                        "ServerSideEncryptionByDefault": {
                            "SSEAlgorithm": "aws:kms",
                            "KMSMasterKeyID": Match.any_value(),
                        },
                    }
                ]
            },
            "VersioningConfiguration": {"Status": "Enabled"},
        },
    )
    t.has_resource_properties(
        "AWS::S3::BucketPolicy",
        {
            "PolicyDocument": {
                "Statement": Match.array_with(
                    [
                        Match.object_like(
                            {
                                "Effect": "Deny",
                                "Condition": {"Bool": {"aws:SecureTransport": "false"}},
                            }
                        )
                    ]
                )
            }
        },
    )
    (bucket,) = dev.resources("RqaData", "AWS::S3::Bucket").values()
    rules = {r["Id"]: r for r in bucket["Properties"]["LifecycleConfiguration"]["Rules"]}
    assert rules["noncurrent"]["NoncurrentVersionExpiration"]["NoncurrentDays"] == 7
    assert rules["staging"]["Prefix"] == "staging/"
    assert rules["staging"]["ExpirationInDays"] == 7
    assert rules["quarantine"]["Prefix"] == "raw/_quarantine/"
    assert rules["raw-tiering"]["Transitions"][0]["StorageClass"] == "INTELLIGENT_TIERING"


def test_kms_key_rotates(dev: Synth) -> None:
    t = dev.template("RqaData")
    t.has_resource_properties(
        "AWS::KMS::Key", {"EnableKeyRotation": True, "PendingWindowInDays": 7}
    )
    t.has_resource_properties("AWS::KMS::Alias", {"AliasName": "alias/rqa-data"})


def test_registry_table_and_sparse_indexes(dev: Synth) -> None:
    t = dev.template("RqaData")
    t.has_resource_properties(
        "AWS::DynamoDB::Table",
        {
            "TableName": "rqa-registry",
            "BillingMode": "PAY_PER_REQUEST",
            "KeySchema": [
                {"AttributeName": "PK", "KeyType": "HASH"},
                {"AttributeName": "SK", "KeyType": "RANGE"},
            ],
            "SSESpecification": {
                "SSEEnabled": True,
                "SSEType": "KMS",
                "KMSMasterKeyId": Match.any_value(),
            },
            "PointInTimeRecoverySpecification": {"PointInTimeRecoveryEnabled": False},
        },
    )
    (table,) = dev.resources("RqaData", "AWS::DynamoDB::Table").values()
    indexes = {
        g["IndexName"]: [k["AttributeName"] for k in g["KeySchema"]]
        for g in table["Properties"]["GlobalSecondaryIndexes"]
    }
    assert indexes == {"GSI1": ["status", "fetched_at"], "GSI2": ["res_run_id", "site_code"]}


def test_secrets_five_users_law_api_and_managed_master(dev: Synth) -> None:
    secrets = dev.resources("RqaData", "AWS::SecretsManager::Secret").values()
    names = sorted(s["Properties"]["Name"] for s in secrets)
    assert names == [
        "rqa/aurora-app",
        "rqa/aurora-etl",
        "rqa/aurora-kb",
        "rqa/aurora-logwriter",
        "rqa/aurora-readonly",
        "rqa/ci-cognito",  # Q17 (phase 2): CDK puts the M2M client values, no generator
        "rqa/law-api",
    ]
    for s in secrets:
        assert "KmsKeyId" in s["Properties"]
        if s["Properties"]["Name"] == "rqa/ci-cognito":
            continue
        generator = s["Properties"]["GenerateSecretString"]
        if s["Properties"]["Name"].startswith("rqa/aurora-"):
            assert generator["ExcludePunctuation"] is True
            assert json.loads(generator["SecretStringTemplate"])["username"].startswith("rqa_")
    # + the Aurora-managed master secret = 7 secrets (D-102).
    (cluster,) = dev.resources("RqaData", "AWS::RDS::DBCluster").values()
    assert cluster["Properties"]["ManageMasterUserPassword"] is True
    assert "MasterUserPassword" not in cluster["Properties"]


def test_ssm_infra_keys(dev: Synth) -> None:
    params = dev.resources("RqaData", "AWS::SSM::Parameter").values()
    assert sorted(p["Properties"]["Name"] for p in params) == [
        "/rqa/infra/aurora_cluster_arn",
        "/rqa/infra/aurora_database",
        "/rqa/infra/cognito_client_id",
        "/rqa/infra/cognito_domain",
        "/rqa/infra/cognito_user_pool_id",
        "/rqa/infra/data_bucket",
        "/rqa/infra/kb_data_source_id",
        "/rqa/infra/kb_id",
        "/rqa/infra/registry_table",
    ]
    for stack_id in dev.stack_ids():
        assert "Outputs" not in dev.raw(stack_id) or all(
            k.startswith("ExportsOutput") for k in dev.raw(stack_id)["Outputs"]
        ), "CfnOutput is not used (13 4 rule 3)"


def test_ddl_custom_resource(dev: Synth) -> None:
    t = dev.template("RqaData")
    t.has_resource_properties(
        "Custom::AuroraDdl",
        {
            "Database": "rqa",
            "MigrationsHash": folder_hash(REPO / "db" / "migrations"),
            "UserSecrets": Match.object_like(
                {
                    u: Match.any_value()
                    for u in ("rqa_kb", "rqa_etl", "rqa_app", "rqa_logwriter", "rqa_readonly")
                }
            ),
        },
    )
    t.has_resource_properties(
        "AWS::Lambda::Function",
        {
            "FunctionName": "rqa-aurora-ddl",
            "Runtime": "python3.12",
            "Architectures": ["arm64"],
            "Handler": "rqa_cdk.ddl.handler.on_event",
            "Timeout": 900,
        },
    )
    t.has_resource_properties(
        "AWS::Logs::LogGroup", {"LogGroupName": "/aws/lambda/rqa-aurora-ddl", "RetentionInDays": 14}
    )
    (resource,) = dev.resources("RqaData", "Custom::AuroraDdl").values()
    depends = set(resource.get("DependsOn", []))
    instances = dev.resources("RqaData", "AWS::RDS::DBInstance")
    assert set(instances) <= depends, "the writer instance must exist before DDL runs"


def test_security_stack(dev: Synth) -> None:
    t = dev.template("RqaSecurity")
    t.has_resource_properties(
        "AWS::CloudTrail::Trail",
        {"TrailName": "rqa-trail", "IsLogging": True, "IsMultiRegionTrail": True},
    )
    trail = next(iter(dev.resources("RqaSecurity", "AWS::CloudTrail::Trail").values()))
    assert "EventSelectors" not in trail["Properties"] or all(
        not s.get("DataResources") for s in trail["Properties"]["EventSelectors"]
    )
    t.has_resource_properties(
        "AWS::S3::Bucket",
        {
            "BucketName": "rqa-trail-" + ACCOUNT,
            "BucketEncryption": {
                "ServerSideEncryptionConfiguration": [
                    {"ServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}
                ]
            },
            "LifecycleConfiguration": {"Rules": [Match.object_like({"ExpirationInDays": 90})]},
        },
    )
    t.has_resource_properties("AWS::AccessAnalyzer::Analyzer", {"Type": "ACCOUNT"})
    # Never auto-emptied (6.4).
    t.resource_count_is("Custom::S3AutoDeleteObjects", 0)


def test_dev_removal_is_destroy(dev: Synth) -> None:
    data = dev.raw("RqaData")["Resources"]
    for type_ in (
        "AWS::S3::Bucket",
        "AWS::DynamoDB::Table",
        "AWS::KMS::Key",
        "AWS::SecretsManager::Secret",
    ):
        for logical_id, res in data.items():
            if res["Type"] == type_:
                assert res.get("DeletionPolicy") == "Delete", logical_id


def test_prodlike_retains_and_protects(prodlike: Synth) -> None:
    data = prodlike.raw("RqaData")["Resources"]
    for type_ in (
        "AWS::S3::Bucket",
        "AWS::DynamoDB::Table",
        "AWS::KMS::Key",
        "AWS::SecretsManager::Secret",
        "AWS::RDS::DBCluster",
    ):
        for logical_id, res in data.items():
            if res["Type"] == type_:
                assert res.get("DeletionPolicy") == "Retain", logical_id
    t = prodlike.template("RqaData")
    t.has_resource_properties("AWS::RDS::DBCluster", {"DeletionProtection": True})
    t.has_resource_properties(
        "AWS::DynamoDB::Table",
        {"PointInTimeRecoverySpecification": {"PointInTimeRecoveryEnabled": True}},
    )
    t.resource_count_is("Custom::S3AutoDeleteObjects", 0)


def test_final_snapshot_keeps_key(synth) -> None:  # type: ignore[no-untyped-def]
    s = synth(aurora_final_snapshot="true")
    data = s.raw("RqaData")["Resources"]
    (key,) = [r for r in data.values() if r["Type"] == "AWS::KMS::Key"]
    (cluster,) = [r for r in data.values() if r["Type"] == "AWS::RDS::DBCluster"]
    assert key["DeletionPolicy"] == "Retain"
    assert cluster["DeletionPolicy"] == "Snapshot"


def test_without_aurora_layer_no_network_no_cluster(synth) -> None:  # type: ignore[no-untyped-def]
    s = synth(layers="base")
    assert s.stack_ids() == ["RqaData", "RqaSecurity"]
    s.template("RqaData").resource_count_is("AWS::RDS::DBCluster", 0)
    s.template("RqaData").resource_count_is("Custom::AuroraDdl", 0)


def test_ddl_feature_off_keeps_cluster(synth) -> None:  # type: ignore[no-untyped-def]
    s = synth(layers="base,aurora", features="-kb_main,-ddl")
    s.template("RqaData").resource_count_is("AWS::RDS::DBCluster", 1)
    s.template("RqaData").resource_count_is("Custom::AuroraDdl", 0)
