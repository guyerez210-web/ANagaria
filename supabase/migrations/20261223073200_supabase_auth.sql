-- Supabase Auth (T09): link each users row to its Supabase Auth user.
-- Additive only: no rows or columns are removed. Matches the User model in backend/app/db.py.

-- auth.users.id of the linked account (a UUID as text), set on first sign-in.
ALTER TABLE public.users ADD COLUMN auth_user_id VARCHAR(36);
CREATE UNIQUE INDEX ix_users_auth_user_id ON public.users (auth_user_id);

-- Passwords now live in Supabase Auth; the old local hash is kept for existing rows but no longer required.
ALTER TABLE public.users ALTER COLUMN password_hash DROP NOT NULL;
