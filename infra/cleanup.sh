#!/bin/bash
# Menghapus SEMUA resource proyek ini, termasuk data pesanan. Tidak bisa dibatalkan.
# Belum pernah dijalankan.
set -uo pipefail
export AWS_PAGER='' AWS_DEFAULT_REGION=us-east-1
read -rp "Ketik HAPUS untuk menghapus proyek: " ok
[ "$ok" = HAPUS ] || exit 1
ACC=$(aws sts get-caller-identity --query Account --output text)

aws cloudwatch delete-alarms --alarm-names ha-web-unhealthy
aws autoscaling delete-auto-scaling-group --auto-scaling-group-name ha-web-asg --force-delete
ALB=$(aws elbv2 describe-load-balancers --names ha-web-alb --query 'LoadBalancers[0].LoadBalancerArn' --output text)
aws elbv2 delete-load-balancer --load-balancer-arn $ALB
echo "Menunggu server dan load balancer berhenti..."
sleep 180
aws elbv2 delete-target-group --target-group-arn $(aws elbv2 describe-target-groups --names ha-web-tg --query 'TargetGroups[0].TargetGroupArn' --output text)
aws ec2 delete-launch-template --launch-template-name ha-web-lt >/dev/null
for sg in ha-web-sg ha-alb-sg; do
  aws ec2 delete-security-group --group-id $(aws ec2 describe-security-groups --filters Name=group-name,Values=$sg --query 'SecurityGroups[0].GroupId' --output text)
done
aws dynamodb delete-table --table-name umkm-orders >/dev/null
for b in anycompany-ha-$ACC-assets anycompany-ha-$ACC-logs; do
  python3 -c "import boto3,sys; x=boto3.resource('s3').Bucket(sys.argv[1]); x.object_versions.delete(); x.delete()" $b
done
echo "Selesai. Cek konsol AWS untuk memastikan tidak ada yang tertinggal."
