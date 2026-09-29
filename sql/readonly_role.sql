-- Run once on the HOSTED database as the owner. The public dashboard should connect with this read-only role,
-- so a bug or leaked credential can never modify or delete data.
CREATE ROLE equity_reader LOGIN PASSWORD 'CHANGE_ME';
GRANT CONNECT ON DATABASE neondb TO equity_reader;           -- replace neondb with your database name
GRANT USAGE ON SCHEMA public TO equity_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO equity_reader;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO equity_reader;
