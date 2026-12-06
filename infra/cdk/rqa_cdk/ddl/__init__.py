"""Aurora DDL: migration runner and AuroraDdl custom resource handler (13-infra-security-ops 3.3).

Pure Python on top of rqa_common.aurora; it must not import aws_cdk because it is shipped inside the
DDL Lambda bundle (rqa_cdk/__init__.py + rqa_cdk/ddl/ + rqa_common + db/migrations).
"""
