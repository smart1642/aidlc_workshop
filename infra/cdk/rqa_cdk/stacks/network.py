"""RqaNetwork: a VPC for Aurora only (13-infra-security-ops.md 3.2).

10.20.0.0/16, two isolated subnets (10.20.20.0/24 in `a`, 10.20.21.0/24 in `c`), an S3 gateway
endpoint and the `sg-aurora` security group with no rules. No NAT, no internet gateway, no public
subnet, no interface endpoint: Aurora is reached through the Data API only.
"""

from __future__ import annotations

from typing import Any

from aws_cdk import Stack
from aws_cdk import aws_ec2 as ec2
from constructs import Construct

from rqa_cdk import naming
from rqa_cdk.config import Ctx
from rqa_cdk.nag import acknowledge

VPC_CIDR = "10.20.0.0/16"
SUBNET_CIDRS = ("10.20.20.0/24", "10.20.21.0/24")


class NetworkStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, *, ctx: Ctx, **kwargs: Any) -> None:
        super().__init__(scope, construct_id, **kwargs)
        self._azs = list(ctx.availability_zones)
        # ec2.Vpc defaults to one NAT gateway: override with 0 + isolated subnets only (3.2).
        self.vpc = ec2.Vpc(
            self,
            "Vpc",
            vpc_name=naming.name("vpc"),
            ip_addresses=ec2.IpAddresses.cidr(VPC_CIDR),
            availability_zones=self._azs,
            nat_gateways=0,
            subnet_configuration=[
                ec2.SubnetConfiguration(
                    name="isolated", subnet_type=ec2.SubnetType.PRIVATE_ISOLATED, cidr_mask=24
                )
            ],
            enable_dns_hostnames=True,
            enable_dns_support=True,
            # Nothing uses the default security group; skip the extra Lambda custom resource.
            restrict_default_security_group=False,
        )
        acknowledge(
            self.vpc,
            "Aurora-only isolated VPC without NAT or IGW; flow logs are off by design (13 3.2).",
            "AwsSolutions-VPC7",
        )
        for subnet, cidr in zip(self.vpc.isolated_subnets, SUBNET_CIDRS, strict=True):
            cfn_subnet = subnet.node.default_child
            if not isinstance(cfn_subnet, ec2.CfnSubnet):
                raise TypeError("unexpected subnet construct")
            cfn_subnet.cidr_block = cidr
        self.vpc.add_gateway_endpoint(
            "S3Endpoint",
            service=ec2.GatewayVpcEndpointAwsService.S3,
            subnets=[ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_ISOLATED)],
        )
        # Group names may not start with "sg-": the design's sg-aurora is named rqa-aurora.
        self.sg_aurora = ec2.SecurityGroup(
            self,
            "SgAurora",
            vpc=self.vpc,
            security_group_name=naming.name("aurora"),
            description="Aurora: no inbound, no outbound (Data API only)",
            allow_all_outbound=False,
        )

    @property
    def availability_zones(self) -> list[str]:
        """The AZs from context: no availability-zones lookup (no fromLookup, 13 1.2)."""
        return self._azs
