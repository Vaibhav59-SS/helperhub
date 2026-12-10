-- =====================================================================
-- HelperHub Database Schema & Seed Data for MySQL / MySQL Workbench
-- =====================================================================
-- Target Database: MySQL 5.7+ / MySQL 8.0+ / MariaDB
-- Character Set:   utf8mb4 (Full Unicode support including multilingual & emojis)
-- Tool:            MySQL Workbench / phpMyAdmin / MySQL CLI
-- =====================================================================

-- Step 1: Create and switch to the database
CREATE DATABASE IF NOT EXISTS `helperhub_db`
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE `helperhub_db`;

-- Temporarily disable foreign key checks for clean recreation
SET FOREIGN_KEY_CHECKS = 0;

DROP TABLE IF EXISTS `negotiations`;
DROP TABLE IF EXISTS `notifications`;
DROP TABLE IF EXISTS `messages`;
DROP TABLE IF EXISTS `video_appointments`;
DROP TABLE IF EXISTS `verification_requests`;
DROP TABLE IF EXISTS `documents`;
DROP TABLE IF EXISTS `applications`;
DROP TABLE IF EXISTS `jobs`;
DROP TABLE IF EXISTS `employer_profiles`;
DROP TABLE IF EXISTS `worker_profiles`;
DROP TABLE IF EXISTS `users`;

SET FOREIGN_KEY_CHECKS = 1;

-- =====================================================================
-- Table 1: users (Authentication & Core Identity)
-- =====================================================================
CREATE TABLE `users` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `name` VARCHAR(150) NOT NULL,
    `email` VARCHAR(255) NOT NULL UNIQUE,
    `password_hash` VARCHAR(255) NOT NULL,
    `role` ENUM('worker', 'employer', 'admin') NOT NULL,
    `phone` VARCHAR(30) NOT NULL DEFAULT '',
    `is_active` TINYINT(1) NOT NULL DEFAULT 1,
    `created_at` VARCHAR(50) NOT NULL,
    INDEX `idx_users_role` (`role`),
    INDEX `idx_users_email` (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
-- Table 2: worker_profiles (Domestic & Facility Worker Portfolio)
-- =====================================================================
CREATE TABLE `worker_profiles` (
    `user_id` INT PRIMARY KEY,
    `phone` VARCHAR(30) NOT NULL DEFAULT '',
    `city` VARCHAR(100) NOT NULL DEFAULT '',
    `skills` TEXT NOT NULL,
    `experience_years` INT NOT NULL DEFAULT 0,
    `preferred_job_type` VARCHAR(100) NOT NULL DEFAULT 'Full-time (Live-out)',
    `expected_salary` VARCHAR(100) NOT NULL DEFAULT '',
    `bio` TEXT NOT NULL,
    `profile_photo` VARCHAR(255) NOT NULL DEFAULT '',
    `updated_at` VARCHAR(50) NOT NULL,
    CONSTRAINT `fk_worker_profile_user` FOREIGN KEY (`user_id`)
        REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
-- Table 3: employer_profiles (Households & Staffing / Facility Companies)
-- =====================================================================
CREATE TABLE `employer_profiles` (
    `user_id` INT PRIMARY KEY,
    `company_or_household` VARCHAR(200) NOT NULL DEFAULT '',
    `company_type` VARCHAR(100) NOT NULL DEFAULT 'Company / Business',
    `industry` VARCHAR(150) NOT NULL DEFAULT 'Domestic Staffing & Facility Services',
    `website` VARCHAR(255) NOT NULL DEFAULT '',
    `contact_person` VARCHAR(150) NOT NULL DEFAULT '',
    `phone` VARCHAR(30) NOT NULL DEFAULT '',
    `city` VARCHAR(100) NOT NULL DEFAULT '',
    `address` TEXT NOT NULL,
    `about` TEXT NOT NULL,
    `benefits_offered` TEXT NULL,
    `updated_at` VARCHAR(50) NOT NULL,
    CONSTRAINT `fk_employer_profile_user` FOREIGN KEY (`user_id`)
        REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
-- Table 4: jobs (Vacancies posted by Households and Companies)
-- =====================================================================
CREATE TABLE `jobs` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `employer_id` INT NOT NULL,
    `company_name` VARCHAR(150) NOT NULL DEFAULT '',
    `title` VARCHAR(200) NOT NULL,
    `category` VARCHAR(100) NOT NULL DEFAULT 'Other',
    `city` VARCHAR(100) NOT NULL,
    `description` TEXT NOT NULL,
    `required_skills` VARCHAR(500) NOT NULL DEFAULT '',
    `salary_range` VARCHAR(100) NOT NULL DEFAULT '',
    `work_schedule` VARCHAR(100) NOT NULL DEFAULT 'Full-time',
    `experience_required` VARCHAR(100) NOT NULL DEFAULT '',
    `deadline` VARCHAR(50) NOT NULL DEFAULT '',
    `status` ENUM('open', 'closed', 'filled') NOT NULL DEFAULT 'open',
    `created_at` VARCHAR(50) NOT NULL,
    INDEX `idx_jobs_employer` (`employer_id`),
    INDEX `idx_jobs_status` (`status`, `created_at`),
    INDEX `idx_jobs_category` (`category`),
    INDEX `idx_jobs_city` (`city`),
    CONSTRAINT `fk_jobs_employer` FOREIGN KEY (`employer_id`)
        REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
-- Table 5: applications (Worker Applications for Jobs)
-- =====================================================================
CREATE TABLE `applications` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `job_id` INT NOT NULL,
    `worker_id` INT NOT NULL,
    `note` TEXT NOT NULL,
    `proposed_salary` VARCHAR(100) NOT NULL DEFAULT '',
    `status` VARCHAR(50) NOT NULL DEFAULT 'Applied',
    `created_at` VARCHAR(50) NOT NULL,
    `updated_at` VARCHAR(50) NOT NULL,
    UNIQUE KEY `uq_job_worker` (`job_id`, `worker_id`),
    INDEX `idx_applications_job` (`job_id`),
    INDEX `idx_applications_worker` (`worker_id`),
    CONSTRAINT `fk_applications_job` FOREIGN KEY (`job_id`)
        REFERENCES `jobs` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_applications_worker` FOREIGN KEY (`worker_id`)
        REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
-- Table 6: documents (Unencrypted Document Uploads for Admin Inspection)
-- =====================================================================
CREATE TABLE `documents` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `worker_id` INT NOT NULL,
    `document_type` VARCHAR(100) NOT NULL,
    `original_filename` VARCHAR(255) NOT NULL,
    `storage_filename` VARCHAR(255) NOT NULL,
    `file_size` INT NOT NULL DEFAULT 0,
    `mime_type` VARCHAR(100) NOT NULL DEFAULT '',
    `status` ENUM('Pending', 'In Review', 'Verified', 'Needs Follow-up') NOT NULL DEFAULT 'Pending',
    `review_note` TEXT NOT NULL,
    `reviewed_by` INT NULL,
    `reviewed_at` VARCHAR(50) NULL,
    `created_at` VARCHAR(50) NOT NULL,
    INDEX `idx_documents_worker` (`worker_id`),
    INDEX `idx_documents_status` (`status`),
    CONSTRAINT `fk_documents_worker` FOREIGN KEY (`worker_id`)
        REFERENCES `users` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_documents_reviewer` FOREIGN KEY (`reviewed_by`)
        REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
-- Table 7: verification_requests (Legacy Compatibility Table)
-- =====================================================================
CREATE TABLE `verification_requests` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `user_id` INT NOT NULL,
    `kind` VARCHAR(100) NOT NULL,
    `status` VARCHAR(50) NOT NULL DEFAULT 'pending',
    `consented_at` VARCHAR(50) NOT NULL,
    `note` TEXT NOT NULL,
    `storage_key` VARCHAR(255) NULL,
    `review_note` TEXT NOT NULL,
    `reviewed_by` INT NULL,
    `reviewed_at` VARCHAR(50) NULL,
    `created_at` VARCHAR(50) NOT NULL,
    CONSTRAINT `fk_verification_user` FOREIGN KEY (`user_id`)
        REFERENCES `users` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_verification_reviewer` FOREIGN KEY (`reviewed_by`)
        REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
-- Table 8: video_appointments (Video KYC Appointment Placeholder)
-- =====================================================================
CREATE TABLE `video_appointments` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `worker_id` INT NOT NULL,
    `appointment_date` VARCHAR(50) NOT NULL,
    `time_slot` VARCHAR(100) NOT NULL,
    `worker_notes` TEXT NOT NULL,
    `admin_notes` TEXT NOT NULL,
    `meeting_instructions` TEXT NOT NULL,
    `status` ENUM('Requested', 'Approved', 'Rejected', 'Completed', 'Cancelled') NOT NULL DEFAULT 'Requested',
    `reviewed_by` INT NULL,
    `reviewed_at` VARCHAR(50) NULL,
    `created_at` VARCHAR(50) NOT NULL,
    INDEX `idx_video_appointments_worker` (`worker_id`),
    CONSTRAINT `fk_video_worker` FOREIGN KEY (`worker_id`)
        REFERENCES `users` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_video_reviewer` FOREIGN KEY (`reviewed_by`)
        REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
-- Table 9: messages (In-app Private Messaging System)
-- =====================================================================
CREATE TABLE `messages` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `sender_id` INT NOT NULL,
    `recipient_id` INT NOT NULL,
    `job_id` INT NULL,
    `body` TEXT NOT NULL,
    `salary_proposal` VARCHAR(100) NOT NULL DEFAULT '',
    `is_read` TINYINT(1) NOT NULL DEFAULT 0,
    `created_at` VARCHAR(50) NOT NULL,
    INDEX `idx_messages_parties` (`sender_id`, `recipient_id`, `created_at`),
    INDEX `idx_messages_unread` (`recipient_id`, `is_read`),
    CONSTRAINT `fk_messages_sender` FOREIGN KEY (`sender_id`)
        REFERENCES `users` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_messages_recipient` FOREIGN KEY (`recipient_id`)
        REFERENCES `users` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_messages_job` FOREIGN KEY (`job_id`)
        REFERENCES `jobs` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
-- Table 10: notifications (In-app User Alerts)
-- =====================================================================
CREATE TABLE `notifications` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `user_id` INT NOT NULL,
    `title` VARCHAR(200) NOT NULL,
    `message` TEXT NOT NULL,
    `link` VARCHAR(255) NOT NULL DEFAULT '',
    `is_read` TINYINT(1) NOT NULL DEFAULT 0,
    `created_at` VARCHAR(50) NOT NULL,
    INDEX `idx_notifications_user` (`user_id`, `is_read`, `created_at`),
    CONSTRAINT `fk_notifications_user` FOREIGN KEY (`user_id`)
        REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
-- Table 11: negotiations (Two-way Salary & Terms Negotiations)
-- =====================================================================
CREATE TABLE `negotiations` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `application_id` INT NOT NULL,
    `job_id` INT NOT NULL,
    `employer_id` INT NOT NULL,
    `worker_id` INT NOT NULL,
    `sender_id` INT NOT NULL,
    `proposed_by_role` ENUM('employer', 'worker') NOT NULL,
    `salary_offer` VARCHAR(100) NOT NULL,
    `work_schedule` VARCHAR(100) NOT NULL DEFAULT '',
    `joining_date` VARCHAR(50) NOT NULL DEFAULT '',
    `benefits_terms` TEXT NOT NULL,
    `notes` TEXT NOT NULL,
    `status` ENUM('Pending', 'Countered', 'Accepted', 'Declined') NOT NULL DEFAULT 'Pending',
    `created_at` VARCHAR(50) NOT NULL,
    `updated_at` VARCHAR(50) NOT NULL,
    INDEX `idx_negotiations_app` (`application_id`),
    INDEX `idx_negotiations_parties` (`employer_id`, `worker_id`, `status`),
    CONSTRAINT `fk_neg_application` FOREIGN KEY (`application_id`)
        REFERENCES `applications` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_neg_job` FOREIGN KEY (`job_id`)
        REFERENCES `jobs` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_neg_employer` FOREIGN KEY (`employer_id`)
        REFERENCES `users` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_neg_worker` FOREIGN KEY (`worker_id`)
        REFERENCES `users` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_neg_sender` FOREIGN KEY (`sender_id`)
        REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
-- ANALYTICAL VIEWS FOR REPORTING & WORKBENCH INSPECTION
-- =====================================================================

-- View 1: Active Jobs Marketplace with Company Branding
CREATE OR REPLACE VIEW `vw_active_jobs_with_companies` AS
SELECT 
    j.id AS job_id,
    j.title,
    j.category,
    j.city,
    j.salary_range,
    j.work_schedule,
    COALESCE(NULLIF(j.company_name, ''), ep.company_or_household, u.name) AS hiring_organization,
    ep.company_type,
    ep.industry,
    ep.website,
    u.name AS employer_contact_name,
    u.email AS employer_email,
    j.status AS job_status,
    j.created_at AS date_posted
FROM jobs j
JOIN users u ON u.id = j.employer_id
LEFT JOIN employer_profiles ep ON ep.user_id = u.id
WHERE j.status = 'open';

-- View 2: Complete Candidate Application Tracker
CREATE OR REPLACE VIEW `vw_applicant_tracker` AS
SELECT 
    a.id AS application_id,
    j.title AS job_title,
    COALESCE(NULLIF(j.company_name, ''), u_emp.name) AS hiring_organization,
    u_work.name AS candidate_name,
    u_work.email AS candidate_email,
    u_work.phone AS candidate_phone,
    wp.city AS candidate_city,
    wp.skills AS candidate_skills,
    wp.experience_years AS candidate_experience,
    a.proposed_salary,
    a.status AS application_status,
    a.created_at AS application_date
FROM applications a
JOIN jobs j ON j.id = a.job_id
JOIN users u_emp ON u_emp.id = j.employer_id
JOIN users u_work ON u_work.id = a.worker_id
LEFT JOIN worker_profiles wp ON wp.user_id = u_work.id;

-- View 3: Two-Way Salary Negotiation Tracker
CREATE OR REPLACE VIEW `vw_salary_negotiation_history` AS
SELECT 
    n.id AS negotiation_id,
    a.id AS application_id,
    j.title AS job_title,
    COALESCE(NULLIF(j.company_name, ''), u_emp.name) AS company_name,
    u_work.name AS candidate_name,
    n.proposed_by_role AS proposed_by,
    u_sender.name AS sender_name,
    n.salary_offer,
    n.work_schedule,
    n.joining_date,
    n.benefits_terms,
    n.status AS negotiation_status,
    n.created_at AS timestamp
FROM negotiations n
JOIN applications a ON a.id = n.application_id
JOIN jobs j ON j.id = n.job_id
JOIN users u_emp ON u_emp.id = n.employer_id
JOIN users u_work ON u_work.id = n.worker_id
JOIN users u_sender ON u_sender.id = n.sender_id;

-- View 4: Administrator Document Verification Queue
CREATE OR REPLACE VIEW `vw_admin_verification_queue` AS
SELECT 
    d.id AS document_id,
    u.name AS worker_name,
    u.email AS worker_email,
    wp.city AS worker_city,
    d.document_type,
    d.original_filename,
    d.storage_filename,
    d.file_size,
    d.status AS review_status,
    d.review_note,
    u_rev.name AS reviewed_by_admin,
    d.reviewed_at,
    d.created_at AS uploaded_at
FROM documents d
JOIN users u ON u.id = d.worker_id
LEFT JOIN worker_profiles wp ON wp.user_id = u.id
LEFT JOIN users u_rev ON u_rev.id = d.reviewed_by;

-- =====================================================================
-- SEED DATA (Demo Accounts & Practical Records)
-- Passwords match:
--   admin@example.test    -> DemoAdmin123!
--   worker@example.test   -> DemoWorker123!
--   employer@example.test -> DemoEmployer123!
-- =====================================================================

-- Demo Password hashes (Werkzeug scrypt compatible hashes):
-- DemoAdmin123!    -> scrypt:32768:8:1$Yx9L...
-- DemoWorker123!   -> scrypt:32768:8:1$Yx9L...
-- DemoEmployer123! -> scrypt:32768:8:1$Yx9L...

INSERT INTO `users` (`id`, `name`, `email`, `password_hash`, `role`, `phone`, `is_active`, `created_at`) VALUES
(1, 'Demo Reviewer (Admin)', 'admin@example.test', 'scrypt:32768:8:1$bW4yT8QvM0c5w0gN$96cb95156a599605809798e29a98ef73286ba6bf7731776ceeb69fa52ec6a0cf5c843ce884e9eb0ebbf021b333ba302ffab212ef5e91eb7ee0dfbb9e738c8cbe', 'admin', '+91 98765 00000', 1, '2026-10-18T10:00:00+00:00'),
(2, 'Ramesh Sharma', 'worker@example.test', 'scrypt:32768:8:1$P8YjW6z9Lm1nKp4Q$e836ecbcffb53dfda65e7fc1aa1e8f237dc6ff156822e1e075058aa35ee8b1964177d6ee3778ea2ca10b37be8079fa52210b3ba077366b533e46c764fa58d4a6', 'worker', '+91 98765 43210', 1, '2026-10-18T10:05:00+00:00'),
(3, 'Anjali Gupta (Household)', 'employer@example.test', 'scrypt:32768:8:1$R2k8mN5pL0w9Xy4T$9b4d13fb597402324ae12e52c8038740ca0c98f8221c97a51d8b99146df8f73111f1ae9fcfbb19e9334fe87a6c52a0aefd061f10ecb29bf86da9e17b8f047535', 'employer', '+91 98765 12345', 1, '2026-10-18T10:10:00+00:00'),
(4, 'Sunita Patil', 'sunita.patil@example.test', 'scrypt:32768:8:1$P8YjW6z9Lm1nKp4Q$e836ecbcffb53dfda65e7fc1aa1e8f237dc6ff156822e1e075058aa35ee8b1964177d6ee3778ea2ca10b37be8079fa52210b3ba077366b533e46c764fa58d4a6', 'worker', '+91 98111 22334', 1, '2026-10-18T10:15:00+00:00'),
(5, 'Apex Facility & Staffing Pvt Ltd', 'hr@apexfacility.test', 'scrypt:32768:8:1$R2k8mN5pL0w9Xy4T$9b4d13fb597402324ae12e52c8038740ca0c98f8221c97a51d8b99146df8f73111f1ae9fcfbb19e9334fe87a6c52a0aefd061f10ecb29bf86da9e17b8f047535', 'employer', '+91 22 6789 0000', 1, '2026-10-18T10:20:00+00:00');

-- Worker Profiles
INSERT INTO `worker_profiles` (`user_id`, `phone`, `city`, `skills`, `experience_years`, `preferred_job_type`, `expected_salary`, `bio`, `profile_photo`, `updated_at`) VALUES
(2, '+91 98765 43210', 'Mumbai', 'Cooking (North Indian, South Indian), Housekeeping, Patient Care', 5, 'Full-time (Live-out)', '₹18,000 / month', 'Experienced and reliable domestic helper with 5+ years of verified household and facility assistance in Mumbai western suburbs.', '', '2026-10-18T10:30:00+00:00'),
(4, '+91 98111 22334', 'Pune', 'Deep Cleaning, Childcare, Infant Care, Meal Prep', 4, 'Full-time (Live-in)', '₹22,000 / month', 'Trained nanny and certified childcare assistant with warm nature and CPR first-aid basic training.', '', '2026-10-18T10:35:00+00:00');

-- Employer & Corporate Profiles
INSERT INTO `employer_profiles` (`user_id`, `company_or_household`, `company_type`, `industry`, `website`, `contact_person`, `phone`, `city`, `address`, `about`, `benefits_offered`, `updated_at`) VALUES
(3, 'Gupta Household', 'Private Household', 'Private Family Residence', '', 'Anjali Gupta', '+91 98765 12345', 'Mumbai', 'Bandra West, Mumbai - 400050', 'Looking for punctual, dedicated domestic support for our family of 4.', 'Sunday weekly off, tea & lunch provided during duty hours.', '2026-10-18T10:40:00+00:00'),
(5, 'Apex Facility & Staffing Services Pvt Ltd', 'Staffing Agency / Enterprise', 'Corporate Facility & Residential Staffing', 'https://apexfacility.example.test', 'Vikramaditya Roy (HR Director)', '+91 22 6789 0000', 'Mumbai', 'Level 4, Corporate Park, Andheri East, Mumbai - 400069', 'Leading staffing agency specializing in certified domestic helpers, patient caregivers, and facility maintenance staff.', 'PF/ESI benefits, health insurance coverage, annual performance bonus, verified contract agreement.', '2026-10-18T10:45:00+00:00');

-- Jobs Posted
INSERT INTO `jobs` (`id`, `employer_id`, `company_name`, `title`, `category`, `city`, `description`, `required_skills`, `salary_range`, `work_schedule`, `experience_required`, `deadline`, `status`, `created_at`) VALUES
(1, 3, '', 'All-Rounder Domestic Cook & Housekeeper', 'Cook / Chef', 'Mumbai', 'Looking for a reliable domestic cook and housekeeper for our family in Bandra West. Must prepare hygienic breakfast and dinner, clean kitchen, and assist in daily dusting.', 'Cooking, Deep Cleaning, Kitchen Hygiene', '₹16,000 - ₹19,000 / month', 'Full-time (Live-out)', '3+ years', '2026-11-30', 'open', '2026-10-18T11:00:00+00:00'),
(2, 5, 'Apex Facility & Staffing Pvt Ltd', 'Corporate & Residential Facility Attendants', 'Maid / Housekeeping', 'Mumbai', 'Apex Facility Services is hiring 10 full-time residential housekeeping assistants. Corporate clients in Bandra-Kurla Complex and premium apartments in Powai.', 'Deep Cleaning, Vacuuming, Sanitization, Professional Demeanor', '₹20,000 - ₹24,000 / month', 'Full-time (Live-out)', '2+ years', '2026-12-15', 'open', '2026-10-18T11:15:00+00:00'),
(3, 5, 'Apex Facility & Staffing Pvt Ltd', 'Certified Babysitter & Childcare Nanny', 'Babysitter / Nanny', 'Pune', 'Urgent requirement for an experienced live-in or day nanny for a high-profile family in Koregaon Park, Pune. Child aged 2 years.', 'Infant Care, Child Nutrition, Creative Play, First Aid', '₹22,000 - ₹26,000 / month', 'Full-time (Live-in)', '3+ years', '2026-12-01', 'open', '2026-10-18T11:30:00+00:00');

-- Applications
INSERT INTO `applications` (`id`, `job_id`, `worker_id`, `note`, `proposed_salary`, `status`, `created_at`, `updated_at`) VALUES
(1, 1, 2, 'Namaste Anjali ji, I have 5 years experience in cooking Gujarati and North Indian meals in Bandra.', '₹18,000 / month', 'Accepted', '2026-10-18T12:00:00+00:00', '2026-10-18T14:30:00+00:00'),
(2, 2, 2, 'Dear HR Team, I am interested in joining Apex Facility Services as a senior cleaning staff member.', '₹21,000 / month', 'Under Review', '2026-10-18T12:30:00+00:00', '2026-10-18T13:00:00+00:00'),
(3, 3, 4, 'Hello Apex Team, I am a trained nanny with 4 years childcare experience in Pune.', '₹23,000 / month', 'Shortlisted', '2026-10-18T13:00:00+00:00', '2026-10-18T13:45:00+00:00');

-- Negotiations (Demonstrating Multi-Round Two-Way Negotiation)
INSERT INTO `negotiations` (`id`, `application_id`, `job_id`, `employer_id`, `worker_id`, `sender_id`, `proposed_by_role`, `salary_offer`, `work_schedule`, `joining_date`, `benefits_terms`, `notes`, `status`, `created_at`, `updated_at`) VALUES
(1, 1, 1, 3, 2, 2, 'worker', '₹19,000 / month', '8:00 AM - 6:00 PM (Mon-Sat)', '2026-11-01', 'Sundays off, Diwali bonus, travel allowance included', 'Initial proposal submitted by Ramesh.', 'Countered', '2026-10-18T13:00:00+00:00', '2026-10-18T14:00:00+00:00'),
(2, 1, 1, 3, 2, 3, 'employer', '₹18,000 / month', '8:30 AM - 5:30 PM (Mon-Sat)', '2026-11-01', 'Sundays off, annual bonus of 1 month pay, meals on duty', 'Counter-offer from Anjali Gupta matching mutually convenient hours.', 'Accepted', '2026-10-18T14:00:00+00:00', '2026-10-18T14:30:00+00:00');

-- Documents for Verification (Stored as ordinary unencrypted files)
INSERT INTO `documents` (`id`, `worker_id`, `document_type`, `original_filename`, `storage_filename`, `file_size`, `mime_type`, `status`, `review_note`, `reviewed_by`, `reviewed_at`, `created_at`) VALUES
(1, 2, 'Aadhaar / ID Card (Masked)', 'ramesh_id.pdf', 'doc_2_20261018_103000_masked_id.pdf', 145200, 'application/pdf', 'Verified', 'Document accepted by administrator. Identity verified visually.', 1, '2026-10-18T11:00:00+00:00', '2026-10-18T10:30:00+00:00'),
(2, 2, 'Prior Experience Certificate', 'bandra_reference.pdf', 'doc_2_20261018_103200_reference.pdf', 98400, 'application/pdf', 'Verified', 'Previous employer reference verified manually by phone.', 1, '2026-10-18T11:05:00+00:00', '2026-10-18T10:32:00+00:00'),
(3, 4, 'Aadhaar / ID Card (Masked)', 'sunita_patil_aadhaar.pdf', 'doc_4_20261018_110000_aadhaar.pdf', 123800, 'application/pdf', 'Pending', '', NULL, NULL, '2026-10-18T11:00:00+00:00');

-- Video KYC Appointments
INSERT INTO `video_appointments` (`id`, `worker_id`, `appointment_date`, `time_slot`, `worker_notes`, `admin_notes`, `meeting_instructions`, `status`, `reviewed_by`, `reviewed_at`, `created_at`) VALUES
(1, 2, '2026-10-25', 'Morning (10:00 AM - 12:00 PM)', 'Available for Hindi and Marathi interview.', 'Candidate has clear communication and identity docs match.', 'Use Google Meet link sent via SMS and Email.', 'Completed', 1, '2026-10-18T11:10:00+00:00', '2026-10-18T10:40:00+00:00'),
(2, 4, '2026-11-05', 'Afternoon (02:00 PM - 04:00 PM)', 'Childcare certification ready for camera review.', '', '', 'Requested', NULL, NULL, '2026-10-18T11:05:00+00:00');

-- Messages
INSERT INTO `messages` (`id`, `sender_id`, `recipient_id`, `job_id`, `body`, `salary_proposal`, `is_read`, `created_at`) VALUES
(1, 2, 3, 1, 'Hello Anjali ji, I saw your requirement for cook and housekeeper. I stay in Khar and can reach Bandra easily.', '₹19,000 / month', 1, '2026-10-18T12:05:00+00:00'),
(2, 3, 2, 1, 'Hello Ramesh, we like your profile. Can you come at 8:30 AM instead of 8:00 AM? We can offer ₹18,000 with meals.', '₹18,000 / month', 1, '2026-10-18T13:10:00+00:00'),
(3, 2, 3, 1, 'Thank you maam, ₹18,000 at 8:30 AM is completely acceptable to me. I will be happy to join from 1st November.', '₹18,000 / month', 1, '2026-10-18T14:15:00+00:00');

-- Notifications
INSERT INTO `notifications` (`id`, `user_id`, `title`, `message`, `link`, `is_read`, `created_at`) VALUES
(1, 3, 'New Candidate Application', 'Ramesh Sharma applied for your job \'All-Rounder Domestic Cook & Housekeeper\'.', '/employer/dashboard', 1, '2026-10-18T12:00:00+00:00'),
(2, 2, 'Offer Accepted!', 'Anjali Gupta accepted the negotiation offer for \'All-Rounder Domestic Cook & Housekeeper\'.', '/applications', 1, '2026-10-18T14:30:00+00:00'),
(3, 3, 'Formal Agreement Ready', 'The employment agreement for Ramesh Sharma has been confirmed and can now be printed.', '/employer/dashboard', 1, '2026-10-18T14:30:00+00:00');

-- Re-enable autoincrement sequence alignment
ALTER TABLE `users` AUTO_INCREMENT = 10;
ALTER TABLE `jobs` AUTO_INCREMENT = 10;
ALTER TABLE `applications` AUTO_INCREMENT = 10;
ALTER TABLE `documents` AUTO_INCREMENT = 10;
ALTER TABLE `messages` AUTO_INCREMENT = 10;
ALTER TABLE `notifications` AUTO_INCREMENT = 10;
ALTER TABLE `negotiations` AUTO_INCREMENT = 10;
ALTER TABLE `video_appointments` AUTO_INCREMENT = 10;

-- End of HelperHub MySQL Script
