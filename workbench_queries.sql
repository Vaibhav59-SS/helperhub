-- =====================================================================
-- HelperHub: Practical SQL Queries for Demonstration in MySQL Workbench
-- =====================================================================
-- Open this file in MySQL Workbench (File -> Open SQL Script...)
-- or paste queries into a SQL Tab and press Ctrl+Enter (or the ⚡ button)
-- =====================================================================

USE `helperhub_db`;

-- ---------------------------------------------------------------------
-- 1. USER ACCOUNTS & ROLE DISTRIBUTION
-- ---------------------------------------------------------------------

-- 1.1 View all registered users with their roles and status
SELECT 
    id, name, email, role, phone, 
    CASE WHEN is_active = 1 THEN 'Active' ELSE 'Suspended' END AS account_status,
    created_at
FROM users
ORDER BY id ASC;

-- 1.2 Summary of users count grouped by role
SELECT 
    role, 
    COUNT(*) AS total_count,
    SUM(CASE WHEN is_active = 1 THEN 1 ELSE 0 END) AS active_users
FROM users
GROUP BY role;


-- ---------------------------------------------------------------------
-- 2. HIRING COMPANIES & EMPLOYER PROFILES
-- ---------------------------------------------------------------------

-- 2.1 View all employers (both corporate staffing agencies & individual households)
SELECT 
    u.id AS employer_id,
    u.name AS contact_person,
    u.email,
    ep.company_or_household,
    ep.company_type,
    ep.industry,
    ep.website,
    ep.city,
    ep.benefits_offered
FROM users u
JOIN employer_profiles ep ON ep.user_id = u.id
ORDER BY ep.company_type DESC;

-- 2.2 Corporate companies hiring on the platform
SELECT 
    company_or_household AS company_name,
    industry,
    website,
    contact_person,
    city,
    benefits_offered
FROM employer_profiles
WHERE company_type LIKE '%Company%' OR company_type LIKE '%Agency%' OR company_type LIKE '%Enterprise%';


-- ---------------------------------------------------------------------
-- 3. JOB MARKETPLACE & COMPANY VACANCIES
-- ---------------------------------------------------------------------

-- 3.1 List all open job postings with company branding and offered pay
SELECT 
    j.id AS job_id,
    j.title AS job_title,
    COALESCE(NULLIF(j.company_name, ''), ep.company_or_household, u.name) AS hiring_organization,
    j.category,
    j.city,
    j.salary_range,
    j.work_schedule,
    j.experience_required,
    j.status,
    j.created_at
FROM jobs j
JOIN users u ON u.id = j.employer_id
LEFT JOIN employer_profiles ep ON ep.user_id = u.id
WHERE j.status = 'open'
ORDER BY j.created_at DESC;

-- 3.2 Job distribution by category and average openings
SELECT 
    category,
    COUNT(*) AS total_jobs,
    SUM(CASE WHEN status = 'open' THEN 1 ELSE 0 END) AS open_jobs,
    SUM(CASE WHEN status = 'filled' THEN 1 ELSE 0 END) AS filled_jobs
FROM jobs
GROUP BY category
ORDER BY total_jobs DESC;


-- ---------------------------------------------------------------------
-- 4. CANDIDATE APPLICATIONS & HIRING PIPELINE
-- ---------------------------------------------------------------------

-- 4.1 Complete candidate application details with job and company
SELECT 
    a.id AS application_id,
    u_work.name AS candidate_name,
    wp.city AS candidate_city,
    wp.skills AS candidate_skills,
    wp.experience_years,
    j.title AS applied_for_job,
    COALESCE(NULLIF(j.company_name, ''), u_emp.name) AS hiring_organization,
    j.salary_range AS job_budget,
    a.proposed_salary AS candidate_proposed_salary,
    a.status AS application_status,
    a.created_at AS applied_date
FROM applications a
JOIN jobs j ON j.id = a.job_id
JOIN users u_emp ON u_emp.id = j.employer_id
JOIN users u_work ON u_work.id = a.worker_id
LEFT JOIN worker_profiles wp ON wp.user_id = u_work.id
ORDER BY a.created_at DESC;

-- 4.2 Application counts by current status
SELECT 
    status,
    COUNT(*) AS total_applications
FROM applications
GROUP BY status;


-- ---------------------------------------------------------------------
-- 5. TWO-WAY SALARY & TERMS NEGOTIATION TRACKER
-- ---------------------------------------------------------------------

-- 5.1 Full history of offers and counter-offers between companies and workers
SELECT 
    n.id AS offer_id,
    a.id AS app_id,
    j.title AS job_title,
    COALESCE(NULLIF(j.company_name, ''), u_emp.name) AS company_name,
    u_work.name AS candidate_name,
    n.proposed_by_role AS proposed_by,
    u_sender.name AS sender_name,
    n.salary_offer,
    n.work_schedule,
    n.joining_date,
    n.benefits_terms,
    n.status AS offer_status,
    n.created_at AS round_time
FROM negotiations n
JOIN applications a ON a.id = n.application_id
JOIN jobs j ON j.id = n.job_id
JOIN users u_emp ON u_emp.id = n.employer_id
JOIN users u_work ON u_work.id = n.worker_id
JOIN users u_sender ON u_sender.id = n.sender_id
ORDER BY n.application_id, n.id ASC;

-- 5.2 Accepted employment offers (Agreed Contracts)
SELECT 
    j.title AS job_title,
    COALESCE(NULLIF(j.company_name, ''), u_emp.name) AS company,
    u_work.name AS hired_worker,
    n.salary_offer AS agreed_salary,
    n.work_schedule AS agreed_schedule,
    n.joining_date AS agreed_joining_date,
    n.benefits_terms AS agreed_benefits,
    n.updated_at AS agreement_date
FROM negotiations n
JOIN jobs j ON j.id = n.job_id
JOIN users u_emp ON u_emp.id = n.employer_id
JOIN users u_work ON u_work.id = n.worker_id
WHERE n.status = 'Accepted';


-- ---------------------------------------------------------------------
-- 6. UNENCRYPTED DOCUMENT UPLOAD & ADMIN VERIFICATION QUEUE
-- ---------------------------------------------------------------------

-- 6.1 View worker uploaded documents with reviewer decision notes
SELECT 
    d.id AS doc_id,
    u.name AS worker_name,
    d.document_type,
    d.original_filename,
    d.storage_filename,
    ROUND(d.file_size / 1024, 1) AS size_kb,
    d.status AS review_status,
    d.review_note,
    u_admin.name AS reviewed_by_admin,
    d.reviewed_at
FROM documents d
JOIN users u ON u.id = d.worker_id
LEFT JOIN users u_admin ON u_admin.id = d.reviewed_by
ORDER BY d.created_at DESC;

-- 6.2 Pending documents waiting for Admin manual inspection
SELECT 
    d.id,
    u.name AS worker_name,
    u.email,
    d.document_type,
    d.storage_filename,
    d.created_at AS uploaded_on
FROM documents d
JOIN users u ON u.id = d.worker_id
WHERE d.status = 'Pending';


-- ---------------------------------------------------------------------
-- 7. VIDEO KYC APPOINTMENT PLACEHOLDERS
-- ---------------------------------------------------------------------

-- 7.1 View all scheduled and completed video verification appointments
SELECT 
    v.id AS appointment_id,
    u.name AS worker_name,
    u.phone AS worker_phone,
    v.appointment_date,
    v.time_slot,
    v.worker_notes,
    v.status,
    u_admin.name AS processed_by_admin
FROM video_appointments v
JOIN users u ON u.id = v.worker_id
LEFT JOIN users u_admin ON u_admin.id = v.reviewed_by
ORDER BY v.appointment_date ASC;


-- ---------------------------------------------------------------------
-- 8. QUERYING THE ANALYTICAL VIEWS
-- ---------------------------------------------------------------------

-- 8.1 View: Active Jobs Marketplace with Companies
SELECT * FROM vw_active_jobs_with_companies;

-- 8.2 View: Applicant Tracker
SELECT * FROM vw_applicant_tracker;

-- 8.3 View: Salary Negotiation History
SELECT * FROM vw_salary_negotiation_history;

-- 8.4 View: Admin Verification Queue
SELECT * FROM vw_admin_verification_queue;
