\set ON_ERROR_STOP on
\getenv app_password APP_PASSWORD
\getenv tracking_password TRACKING_PASSWORD
CREATE ROLE factorypulse LOGIN PASSWORD :'app_password';
CREATE ROLE tracking LOGIN PASSWORD :'tracking_password';
CREATE DATABASE factorypulse OWNER factorypulse;
CREATE DATABASE factorypulse_mlflow OWNER tracking;
REVOKE ALL ON DATABASE factorypulse FROM PUBLIC;
REVOKE ALL ON DATABASE factorypulse_mlflow FROM PUBLIC;
REVOKE CONNECT ON DATABASE postgres FROM PUBLIC;
REVOKE CONNECT ON DATABASE template1 FROM PUBLIC;
