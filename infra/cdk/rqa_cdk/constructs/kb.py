"""Bedrock KB `rqa-kb-main` on Aurora pgvector + its S3 data source (07-parse-ingest-kb.md 12.1,
13-infra-security-ops.md 3.3).

Titan V2 1024 (config/models.yaml `kb_embedding`), chunking NONE (one file = one vector), data
source `curated/kb/` with `data_deletion_policy = RETAIN`. The vector table is
`bedrock_integration.bedrock_kb` from db/migrations 0006 (columns id · embedding · chunks ·
metadata · custom_metadata). The KB waits for AuroraDdl (the table must exist). HYBRID search is
a Retrieve setting of the caller, not of the KB. L1 field names are to be checked at the first
deploy (H-71).
"""

from __future__ import annotations

from aws_cdk import CfnResource, Stack
from aws_cdk import aws_bedrock as bedrock
from aws_cdk import aws_iam as iam
from aws_cdk import aws_kms as kms
from aws_cdk import aws_s3 as s3
from constructs import Construct

from rqa_cdk import naming
from rqa_cdk.models import embedding, foundation_model_arn

KB_NAME = naming.name("kb", "main")
DATA_SOURCE_NAME = naming.name("kb", "main", "curated")
KB_PREFIX = "curated/kb/"
VECTOR_TABLE = "bedrock_integration.bedrock_kb"
FIELD_MAPPING = {
    "primaryKeyField": "id",
    "vectorField": "embedding",
    "textField": "chunks",
    "metadataField": "metadata",
    "customMetadataField": "custom_metadata",
}


class KnowledgeBase(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        role: iam.IRole,
        bucket: s3.IBucket,
        key: kms.IKey,
        cluster_arn: str,
        kb_secret_arn: str,
        database: str,
        after: CfnResource | Construct | None = None,
    ) -> None:
        super().__init__(scope, construct_id)
        stack = Stack.of(self)
        model_id, dims = embedding()
        self.embedding_model_arn = foundation_model_arn(stack, model_id)
        self.kb = bedrock.CfnKnowledgeBase(
            self,
            "KnowledgeBase",
            name=KB_NAME,
            description="rqa main KB: curated/kb/ pieces, Titan V2 on Aurora pgvector (07 12)",
            role_arn=role.role_arn,
            knowledge_base_configuration=bedrock.CfnKnowledgeBase.KnowledgeBaseConfigurationProperty(
                type="VECTOR",
                vector_knowledge_base_configuration=bedrock.CfnKnowledgeBase.VectorKnowledgeBaseConfigurationProperty(
                    embedding_model_arn=self.embedding_model_arn,
                    embedding_model_configuration=bedrock.CfnKnowledgeBase.EmbeddingModelConfigurationProperty(
                        bedrock_embedding_model_configuration=bedrock.CfnKnowledgeBase.BedrockEmbeddingModelConfigurationProperty(
                            dimensions=dims
                        )
                    ),
                ),
            ),
            storage_configuration=bedrock.CfnKnowledgeBase.StorageConfigurationProperty(
                type="RDS",
                rds_configuration=bedrock.CfnKnowledgeBase.RdsConfigurationProperty(
                    resource_arn=cluster_arn,
                    credentials_secret_arn=kb_secret_arn,
                    database_name=database,
                    table_name=VECTOR_TABLE,
                    field_mapping=bedrock.CfnKnowledgeBase.RdsFieldMappingProperty(
                        primary_key_field=FIELD_MAPPING["primaryKeyField"],
                        vector_field=FIELD_MAPPING["vectorField"],
                        text_field=FIELD_MAPPING["textField"],
                        metadata_field=FIELD_MAPPING["metadataField"],
                        custom_metadata_field=FIELD_MAPPING["customMetadataField"],
                    ),
                ),
            ),
        )
        if after is not None:
            self.kb.node.add_dependency(after)
        self.kb.node.add_dependency(role)
        self.data_source = bedrock.CfnDataSource(
            self,
            "DataSource",
            name=DATA_SOURCE_NAME,
            description="s3://<data bucket>/curated/kb/ (07 11)",
            knowledge_base_id=self.kb.attr_knowledge_base_id,
            data_deletion_policy="RETAIN",
            data_source_configuration=bedrock.CfnDataSource.DataSourceConfigurationProperty(
                type="S3",
                s3_configuration=bedrock.CfnDataSource.S3DataSourceConfigurationProperty(
                    bucket_arn=bucket.bucket_arn,
                    inclusion_prefixes=[KB_PREFIX],
                ),
            ),
            server_side_encryption_configuration=bedrock.CfnDataSource.ServerSideEncryptionConfigurationProperty(
                kms_key_arn=key.key_arn
            ),
            vector_ingestion_configuration=bedrock.CfnDataSource.VectorIngestionConfigurationProperty(
                chunking_configuration=bedrock.CfnDataSource.ChunkingConfigurationProperty(
                    chunking_strategy="NONE"
                )
            ),
        )
        self.kb_id = self.kb.attr_knowledge_base_id
        self.kb_arn = self.kb.attr_knowledge_base_arn
        self.data_source_id = self.data_source.attr_data_source_id
