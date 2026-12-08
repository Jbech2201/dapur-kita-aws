#!/bin/bash
# Pasang versi kode terbaru tanpa mematikan web: naik ke 4 server, lalu kembali ke 2.
# (Learner Lab menolak instance refresh.)
set -euo pipefail
export AWS_PAGER='' AWS_DEFAULT_REGION=us-east-1
cd "$(dirname "$0")/.."

ACC=$(aws sts get-caller-identity --query Account --output text)
B=anycompany-ha-$ACC-assets
aws s3 cp app/app.py s3://$B/app.py
UD=$(sed "s/__BUCKET__/$B/" infra/user-data.sh | base64 -w0)
V=$(aws ec2 create-launch-template-version --launch-template-name ha-web-lt --source-version '$Default' --launch-template-data "{\"UserData\":\"$UD\"}" --query LaunchTemplateVersion.VersionNumber --output text)
aws ec2 modify-launch-template --launch-template-name ha-web-lt --default-version $V >/dev/null

TG=$(aws elbv2 describe-target-groups --names ha-web-tg --query 'TargetGroups[0].TargetGroupArn' --output text)
capacity() { aws autoscaling set-desired-capacity --auto-scaling-group-name ha-web-asg --desired-capacity $1; }
# Apa pun yang terjadi, kembalikan ke 2 server.
trap 'capacity 2' EXIT
capacity 4
for n in $(seq 60); do
  sleep 10
  h=$(aws elbv2 describe-target-health --target-group-arn $TG --query "length(TargetHealthDescriptions[?TargetHealth.State=='healthy'])" --output text)
  echo "sehat=$h"
  [ $h -ge 4 ] && { echo "Versi $V terpasang."; exit 0; }
done
echo "Server baru tidak sehat, periksa user-data." >&2
exit 1
