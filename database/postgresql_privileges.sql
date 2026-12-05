-- Execute as a database administrator AFTER creating all objects as campaign_owner.
-- Existing campaign_owner (NOLOGIN) and campaign_app roles are required.
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
REVOKE ALL ON SCHEMA campaign FROM PUBLIC;
REVOKE CREATE ON SCHEMA campaign FROM campaign_app;
-- PUBLIC has TEMP by default. Remove it in this dedicated database as well.
DO $$
BEGIN
    EXECUTE format('REVOKE CREATE, TEMPORARY ON DATABASE %I FROM PUBLIC, campaign_app', current_database());
END
$$;
GRANT USAGE ON SCHEMA campaign TO campaign_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA campaign TO campaign_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA campaign TO campaign_app;
ALTER DEFAULT PRIVILEGES FOR ROLE campaign_owner IN SCHEMA campaign
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO campaign_app;
ALTER DEFAULT PRIVILEGES FOR ROLE campaign_owner IN SCHEMA campaign
    GRANT USAGE, SELECT ON SEQUENCES TO campaign_app;
