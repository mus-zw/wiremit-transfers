-- Demo data. All names and emails are fake.
-- Dates are relative to now() so the reporting queries give the same shape of
-- result on any day the demo is run.
-- Fee rule: fee = 3% of amount, minimum 2.00; total = amount + fee.

INSERT INTO customers (full_name, email) VALUES
    ('Tendai Moyo',      'tendai.moyo@example.com'),       -- id 1
    ('Rudo Chikwanha',   'rudo.chikwanha@example.com'),    -- id 2
    ('Tatenda Ncube',    'tatenda.ncube@example.com'),     -- id 3
    ('Nyasha Dube',      'nyasha.dube@example.com'),       -- id 4: recipient, but never sent a transfer
    ('Kudakwashe Sibanda', 'kuda.sibanda@example.com');    -- id 5: no recipients, no transfers

INSERT INTO recipients (customer_id, full_name, phone, country) VALUES
    (1, 'Chipo Moyo',      '+263771000001', 'ZW'),  -- id 1
    (1, 'Farai Moyo',      '+27821000002',  'ZA'),  -- id 2
    (2, 'Tsitsi Chikwanha','+263772000003', 'ZW'),  -- id 3
    (3, 'Blessing Ncube',  '+263773000004', 'ZW'),  -- id 4
    (4, 'Simba Dube',      '+263774000005', 'ZW');  -- id 5

INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status, created_at) VALUES
    -- PENDING older than 1 hour: appear in query (a)
    (1, 1,  100.00,  3.00,  103.00, 'PENDING',   now() - interval '3 hours'),
    (2, 3,  250.00,  7.50,  257.50, 'PENDING',   now() - interval '2 days'),
    -- PENDING but only 10 minutes old: must NOT appear in query (a)
    (3, 4,   50.00,  2.00,   52.00, 'PENDING',   now() - interval '10 minutes'),

    -- This calendar month. GREATEST keeps the date inside the current month
    -- even when the demo runs on the 1st.
    (1, 2,  500.00, 15.00,  515.00, 'PAID',      GREATEST(date_trunc('month', now()), now() - interval '1 day')),
    (1, 1,  200.00,  6.00,  206.00, 'PAID',      GREATEST(date_trunc('month', now()), now() - interval '3 days')),
    (2, 3, 1000.00, 30.00, 1030.00, 'PAID',      GREATEST(date_trunc('month', now()), now() - interval '2 days')),
    (3, 4,   75.00,  2.25,   77.25, 'PAID',      GREATEST(date_trunc('month', now()), now() - interval '4 hours')),
    (1, 1,  120.00,  3.60,  123.60, 'FAILED',    GREATEST(date_trunc('month', now()), now() - interval '2 days')),
    (2, 3,  400.00, 12.00,  412.00, 'CANCELLED', GREATEST(date_trunc('month', now()), now() - interval '1 day')),
    (3, 4,   80.00,  2.40,   82.40, 'FAILED',    GREATEST(date_trunc('month', now()), now() - interval '5 hours')),

    -- Last month: excluded from query (b)
    (1, 2,  300.00,  9.00,  309.00, 'PAID',      date_trunc('month', now()) - interval '5 days'),
    (2, 3,  150.00,  4.50,  154.50, 'PAID',      date_trunc('month', now()) - interval '5 days'),
    (3, 4,   60.00,  2.00,   62.00, 'CANCELLED', date_trunc('month', now()) - interval '5 days');
