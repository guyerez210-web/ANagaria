-- View-only share links to a design (TASKS.md #10). Matches the ShareLink model in backend/app/db.py.
-- Only the SHA-256 of each link's token is stored; the token itself exists only in the link.

CREATE TABLE public.share_links (
	id SERIAL NOT NULL,
	config_id VARCHAR(40) NOT NULL,
	token_hash VARCHAR(64) NOT NULL,
	created_by INTEGER,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
	revoked_at TIMESTAMP WITH TIME ZONE,
	PRIMARY KEY (id),
	UNIQUE (token_hash),
	FOREIGN KEY(config_id) REFERENCES public.configurations (id),
	FOREIGN KEY(created_by) REFERENCES public.users (id)
);

CREATE INDEX ix_share_links_config_id ON public.share_links (config_id);

-- Same stance as every other table: RLS on, no policies, no Data API access. Only the backend reads it.
ALTER TABLE public.share_links ENABLE ROW LEVEL SECURITY;

DO $$
BEGIN
	IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
		REVOKE ALL ON public.share_links FROM anon, authenticated;
		REVOKE ALL ON SEQUENCE public.share_links_id_seq FROM anon, authenticated;
	END IF;
END
$$;
