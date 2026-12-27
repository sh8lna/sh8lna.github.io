ALTER TABLE public.jobs
  ADD COLUMN IF NOT EXISTS salary_min numeric DEFAULT NULL,
  ADD COLUMN IF NOT EXISTS salary_max numeric DEFAULT NULL,
  ADD COLUMN IF NOT EXISTS salary_currency text DEFAULT NULL,
  ADD COLUMN IF NOT EXISTS salary_period text DEFAULT NULL,
  ADD COLUMN IF NOT EXISTS salary_text text DEFAULT NULL,
  ADD COLUMN IF NOT EXISTS salary_stated boolean DEFAULT false,
  ADD COLUMN IF NOT EXISTS application_contacts jsonb DEFAULT '[]'::jsonb;
