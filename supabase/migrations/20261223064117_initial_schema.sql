-- Initial schema for the wardrobe platform (14 tables).
--
-- Generated from the SQLAlchemy models in backend/app/db.py with the PostgreSQL
-- dialect, so it is identical to what Base.metadata.create_all() builds.
-- Keep the two in sync: any change to the models needs a new migration
-- (supabase migration new <name>), and `python -m app.schema_check` (in backend/)
-- verifies that a database matches the models.
--
-- Defaults (created_at, active, role, status values) are set by the backend,
-- not by the database, exactly as in the models.

CREATE TABLE public.users (
	id SERIAL NOT NULL,
	email VARCHAR(200) NOT NULL,
	name VARCHAR(120) NOT NULL,
	phone VARCHAR(40) NOT NULL,
	password_hash VARCHAR(300) NOT NULL,
	role VARCHAR(20) NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id)
);

CREATE UNIQUE INDEX ix_users_email ON public.users (email);

CREATE TABLE public.materials (
	code VARCHAR(40) NOT NULL,
	name VARCHAR(80) NOT NULL,
	color VARCHAR(20) NOT NULL,
	edge VARCHAR(20) NOT NULL,
	active BOOLEAN NOT NULL,
	sort INTEGER NOT NULL,
	PRIMARY KEY (code)
);

CREATE TABLE public.catalog_models (
	id SERIAL NOT NULL,
	category VARCHAR(20) NOT NULL,
	title VARCHAR(120) NOT NULL,
	description TEXT NOT NULL,
	template JSON NOT NULL,
	fixed_price INTEGER,
	active BOOLEAN NOT NULL,
	sort INTEGER NOT NULL,
	PRIMARY KEY (id)
);

CREATE TABLE public.payment_events (
	id SERIAL NOT NULL,
	event_id VARCHAR(120) NOT NULL,
	provider_ref VARCHAR(80) NOT NULL,
	status VARCHAR(20) NOT NULL,
	result VARCHAR(40) NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (event_id)
);

CREATE TABLE public.audit_events (
	id SERIAL NOT NULL,
	actor_id INTEGER,
	action VARCHAR(60) NOT NULL,
	resource VARCHAR(80) NOT NULL,
	meta JSON NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id)
);

CREATE TABLE public.rule_sets (
	id SERIAL NOT NULL,
	kind VARCHAR(20) NOT NULL,
	version INTEGER NOT NULL,
	data JSON NOT NULL,
	author_id INTEGER,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (kind, version),
	FOREIGN KEY(author_id) REFERENCES public.users (id)
);

CREATE INDEX ix_rule_sets_kind ON public.rule_sets (kind);

CREATE TABLE public.configurations (
	id VARCHAR(40) NOT NULL,
	owner_id INTEGER,
	guest_token VARCHAR(80),
	model_id INTEGER,
	version INTEGER NOT NULL,
	data JSON NOT NULL,
	saved BOOLEAN NOT NULL,
	locked BOOLEAN NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(owner_id) REFERENCES public.users (id),
	FOREIGN KEY(model_id) REFERENCES public.catalog_models (id)
);

CREATE INDEX ix_configurations_owner_id ON public.configurations (owner_id);

CREATE TABLE public.configuration_versions (
	id SERIAL NOT NULL,
	config_id VARCHAR(40) NOT NULL,
	version INTEGER NOT NULL,
	data JSON NOT NULL,
	author_id INTEGER,
	source VARCHAR(20) NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (config_id, version),
	FOREIGN KEY(config_id) REFERENCES public.configurations (id),
	FOREIGN KEY(author_id) REFERENCES public.users (id)
);

CREATE INDEX ix_configuration_versions_config_id ON public.configuration_versions (config_id);

CREATE TABLE public.quotes (
	id SERIAL NOT NULL,
	config_id VARCHAR(40) NOT NULL,
	config_version INTEGER NOT NULL,
	pricing_version INTEGER NOT NULL,
	lines JSON NOT NULL,
	total INTEGER NOT NULL,
	currency VARCHAR(8) NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(config_id) REFERENCES public.configurations (id)
);

CREATE INDEX ix_quotes_config_id ON public.quotes (config_id);

CREATE TABLE public.conversations (
	id VARCHAR(40) NOT NULL,
	config_id VARCHAR(40) NOT NULL,
	messages JSON NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(config_id) REFERENCES public.configurations (id)
);

CREATE INDEX ix_conversations_config_id ON public.conversations (config_id);

CREATE TABLE public.orders (
	id SERIAL NOT NULL,
	customer_id INTEGER NOT NULL,
	config_id VARCHAR(40) NOT NULL,
	submitted_version INTEGER NOT NULL,
	current_version INTEGER NOT NULL,
	current_quote_id INTEGER NOT NULL,
	status VARCHAR(40) NOT NULL,
	carpenter_note TEXT NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(customer_id) REFERENCES public.users (id),
	FOREIGN KEY(config_id) REFERENCES public.configurations (id),
	FOREIGN KEY(current_quote_id) REFERENCES public.quotes (id)
);

CREATE INDEX ix_orders_customer_id ON public.orders (customer_id);

CREATE INDEX ix_orders_status ON public.orders (status);

CREATE TABLE public.professional_reviews (
	id SERIAL NOT NULL,
	order_id INTEGER NOT NULL,
	config_version INTEGER NOT NULL,
	quote_id INTEGER NOT NULL,
	reviewer_id INTEGER NOT NULL,
	outcome VARCHAR(20) NOT NULL,
	notes TEXT NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(order_id) REFERENCES public.orders (id),
	FOREIGN KEY(quote_id) REFERENCES public.quotes (id),
	FOREIGN KEY(reviewer_id) REFERENCES public.users (id)
);

CREATE INDEX ix_professional_reviews_order_id ON public.professional_reviews (order_id);

CREATE TABLE public.customer_acceptances (
	id SERIAL NOT NULL,
	order_id INTEGER NOT NULL,
	config_version INTEGER NOT NULL,
	quote_id INTEGER NOT NULL,
	user_id INTEGER NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(order_id) REFERENCES public.orders (id),
	FOREIGN KEY(quote_id) REFERENCES public.quotes (id),
	FOREIGN KEY(user_id) REFERENCES public.users (id)
);

CREATE INDEX ix_customer_acceptances_order_id ON public.customer_acceptances (order_id);

CREATE TABLE public.payments (
	id SERIAL NOT NULL,
	order_id INTEGER NOT NULL,
	quote_id INTEGER NOT NULL,
	config_version INTEGER NOT NULL,
	amount INTEGER NOT NULL,
	currency VARCHAR(8) NOT NULL,
	provider_ref VARCHAR(80) NOT NULL,
	url VARCHAR(400) NOT NULL,
	status VARCHAR(20) NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(order_id) REFERENCES public.orders (id),
	FOREIGN KEY(quote_id) REFERENCES public.quotes (id),
	UNIQUE (provider_ref)
);

CREATE INDEX ix_payments_order_id ON public.payments (order_id);


-- Access control.
-- Only the backend reads and writes these tables: it connects as the table owner,
-- which RLS does not restrict. With RLS on and no policies, Supabase's public Data API
-- roles (anon, authenticated) get no rows, even if a later grant exposes a table.
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.materials ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.catalog_models ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.payment_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.rule_sets ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.configurations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.configuration_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.quotes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.professional_reviews ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.customer_acceptances ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.payments ENABLE ROW LEVEL SECURITY;

-- Remove the Data API roles' table and sequence privileges in this schema.
-- Guarded so the migration also runs on a plain Postgres without Supabase roles.
DO $$
BEGIN
	IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
		REVOKE ALL ON ALL TABLES IN SCHEMA public FROM anon, authenticated;
		REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM anon, authenticated;
	END IF;
END
$$;
