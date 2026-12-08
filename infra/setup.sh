#!/bin/bash
# Memasang seluruh proyek dari nol. Jalankan di AWS CloudShell (us-east-1) dari folder repo.
# Disusun ulang dari perintah yang dipakai bertahap; versi gabungan ini belum diuji dari nol.
set -euo pipefail
export AWS_PAGER='' AWS_DEFAULT_REGION=us-east-1
cd "$(dirname "$0")/.."

ACC=$(aws sts get-caller-identity --query Account --output text)
B=anycompany-ha-$ACC-assets
L=anycompany-ha-$ACC-logs
VPC=$(aws ec2 describe-vpcs --filters Name=is-default,Values=true --query 'Vpcs[0].VpcId' --output text)
subnet() { aws ec2 describe-subnets --filters Name=vpc-id,Values=$VPC Name=availability-zone,Values=$1 Name=default-for-az,Values=true --query 'Subnets[0].SubnetId' --output text; }
S1=$(subnet us-east-1a); S2=$(subnet us-east-1b)
AMI=$(aws ssm get-parameter --name /aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64 --query Parameter.Value --output text)

# 1. S3: kode web dan log akses
aws s3 mb s3://$B
aws s3 mb s3://$L
aws s3api put-bucket-versioning --bucket $B --versioning-configuration Status=Enabled
aws s3api put-bucket-policy --bucket $L --policy '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"logging.s3.amazonaws.com"},"Action":"s3:PutObject","Resource":"arn:aws:s3:::'$L'/*","Condition":{"StringEquals":{"aws:SourceAccount":"'$ACC'"}}}]}'
aws s3api put-bucket-logging --bucket $B --bucket-logging-status '{"LoggingEnabled":{"TargetBucket":"'$L'","TargetPrefix":"assets/"}}'
aws s3 cp app/app.py s3://$B/app.py

# 2. DynamoDB: pesanan
aws dynamodb create-table --table-name umkm-orders --attribute-definitions AttributeName=id,AttributeType=S --key-schema AttributeName=id,KeyType=HASH --billing-mode PAY_PER_REQUEST >/dev/null
aws dynamodb wait table-exists --table-name umkm-orders
sleep 10
aws dynamodb update-continuous-backups --table-name umkm-orders --point-in-time-recovery-specification PointInTimeRecoveryEnabled=true >/dev/null

# 3. Security group: internet -> load balancer -> server
ALBSG=$(aws ec2 create-security-group --group-name ha-alb-sg --description 'ALB HTTP' --vpc-id $VPC --query GroupId --output text)
aws ec2 authorize-security-group-ingress --group-id $ALBSG --protocol tcp --port 80 --cidr 0.0.0.0/0 >/dev/null
WEBSG=$(aws ec2 create-security-group --group-name ha-web-sg --description 'Web from ALB only' --vpc-id $VPC --query GroupId --output text)
aws ec2 authorize-security-group-ingress --group-id $WEBSG --protocol tcp --port 80 --source-group $ALBSG >/dev/null

# 4. Launch template
UD=$(sed "s/__BUCKET__/$B/" infra/user-data.sh | base64 -w0)
aws ec2 create-launch-template --launch-template-name ha-web-lt --launch-template-data "{\"ImageId\":\"$AMI\",\"InstanceType\":\"t3.micro\",\"SecurityGroupIds\":[\"$WEBSG\"],\"UserData\":\"$UD\",\"IamInstanceProfile\":{\"Name\":\"LabInstanceProfile\"},\"MetadataOptions\":{\"HttpTokens\":\"required\"},\"BlockDeviceMappings\":[{\"DeviceName\":\"/dev/xvda\",\"Ebs\":{\"Encrypted\":true}}],\"TagSpecifications\":[{\"ResourceType\":\"instance\",\"Tags\":[{\"Key\":\"Name\",\"Value\":\"ha-web\"}]}]}" >/dev/null

# 5. Load balancer
TG=$(aws elbv2 create-target-group --name ha-web-tg --protocol HTTP --port 80 --vpc-id $VPC --health-check-path /health --health-check-interval-seconds 10 --healthy-threshold-count 2 --unhealthy-threshold-count 2 --query 'TargetGroups[0].TargetGroupArn' --output text)
ALB=$(aws elbv2 create-load-balancer --name ha-web-alb --subnets $S1 $S2 --security-groups $ALBSG --query 'LoadBalancers[0].LoadBalancerArn' --output text)
aws elbv2 create-listener --load-balancer-arn $ALB --protocol HTTP --port 80 --default-actions Type=forward,TargetGroupArn=$TG >/dev/null

# 6. Auto Scaling
aws autoscaling create-auto-scaling-group --auto-scaling-group-name ha-web-asg --launch-template LaunchTemplateName=ha-web-lt,Version='$Default' --min-size 2 --max-size 4 --desired-capacity 2 --vpc-zone-identifier $S1,$S2 --target-group-arns $TG --health-check-type ELB --health-check-grace-period 90
aws autoscaling put-scaling-policy --auto-scaling-group-name ha-web-asg --policy-name cpu50 --policy-type TargetTrackingScaling --target-tracking-configuration '{"PredefinedMetricSpecification":{"PredefinedMetricType":"ASGAverageCPUUtilization"},"TargetValue":50}' >/dev/null

# 7. Alarm
aws cloudwatch put-metric-alarm --alarm-name ha-web-unhealthy --namespace AWS/ApplicationELB --metric-name UnHealthyHostCount --dimensions Name=LoadBalancer,Value=${ALB#*loadbalancer/} Name=TargetGroup,Value=${TG##*:} --statistic Maximum --period 60 --evaluation-periods 1 --threshold 1 --comparison-operator GreaterThanOrEqualToThreshold

echo "Selesai. Tunggu beberapa menit, lalu buka:"
aws elbv2 describe-load-balancers --load-balancer-arns $ALB --query 'LoadBalancers[0].DNSName' --output text
