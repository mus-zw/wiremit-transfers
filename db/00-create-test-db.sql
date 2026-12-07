-- Runs once, on an empty data volume, before schema.sql and seed.sql.
-- Creates a separate database for the test suite so tests never touch the
-- seeded dev data. The tests apply schema.sql to it themselves (conftest.py).
CREATE DATABASE wiremit_test;
