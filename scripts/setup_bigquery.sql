-- BigQuery telemetry dataset setup for OpsPulse Live (run once in Cloud Shell or BigQuery Studio)
CREATE SCHEMA IF NOT EXISTS `prod_ops`
OPTIONS(location = 'asia-south1');

CREATE OR REPLACE TABLE `prod_ops.gateway_metrics_1m` (
  ts TIMESTAMP,
  incident_id STRING,
  service STRING,
  region STRING,
  severity STRING,
  error_rate FLOAT64,
  latency_ms INT64,
  revenue_at_risk_inr_per_min INT64,
  suspected_commit STRING
);

INSERT INTO `prod_ops.gateway_metrics_1m` VALUES
  (CURRENT_TIMESTAMP(), 'INC-2048', 'upi-checkout-gateway', 'asia-south1', 'P1', 14.8, 2840, 48000, 'rel-v4.19.2'),
  (TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 3 MINUTE), 'INC-2048', 'upi-checkout-gateway', 'asia-south1', 'P1', 13.9, 2610, 48000, 'rel-v4.19.2'),
  (CURRENT_TIMESTAMP(), 'INC-2049', 'invoice-gst-sync', 'asia-south2', 'P2', 4.2, 960, 6500, 'rel-v2.8.0');
