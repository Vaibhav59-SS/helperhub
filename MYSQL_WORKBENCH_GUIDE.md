# HelperHub – MySQL & MySQL Workbench Complete Guide
> **College Project Guide: Database Creation, Inspection & Reverse Engineered EER Diagrams using MySQL Workbench**

---

## 1. Overview & Architecture

HelperHub supports full relational database operations compatible with **MySQL Workbench**, **MySQL Server 8.0+**, **MariaDB**, and **XAMPP / WAMP**.

All relational tables, foreign key constraints (`ON DELETE CASCADE`), indexes, analytical views, and seed demo accounts are pre-packaged in:
- **`helperhub_mysql.sql`**: Full DDL & DML script to create `helperhub_db`, 11 tables, 4 views, and demo records.
- **`workbench_queries.sql`**: Curated queries for live project viva / professor demonstration.
- **`export_to_mysql.py`**: Python script to export current SQLite data to MySQL.

---

## 2. Prerequisites

1. **MySQL Server**:
   - Option A: **MySQL Community Server 8.0** (Standalone service on port 3306)
   - Option B: **XAMPP** (Start the MySQL module from XAMPP Control Panel)
   - Option C: **WAMP** or **Docker**
2. **MySQL Workbench**:
   - Free official GUI from Oracle: [Download MySQL Workbench](https://dev.mysql.com/downloads/workbench/)

---

## 3. Step-by-Step: Setting Up the Database in MySQL Workbench

### Step 3.1: Open MySQL Workbench & Connect
1. Open **MySQL Workbench** from your Start Menu.
2. In the **MySQL Connections** home screen, click on **`Local instance MySQL80`** (or your connection name).
3. If prompted, enter your MySQL root password (if using XAMPP, password is often blank/empty).
4. You are now inside the MySQL Workbench Query Editor.

---

### Step 3.2: Execute `helperhub_mysql.sql`
1. In MySQL Workbench, click **File** -> **Open SQL Script...** (or press `Ctrl + Shift + O`).
2. Navigate to your project folder and select **`helperhub_mysql.sql`**.
3. The SQL script will open in a query tab.
4. Click the **Execute (⚡ Lightning Bolt)** icon on the toolbar (or press `Ctrl + Shift + Enter`).
5. Check the **Output Panel** at the bottom:
   - Green checkmarks will confirm:
     - `CREATE DATABASE helperhub_db`
     - 11 tables created with foreign keys (`users`, `worker_profiles`, `employer_profiles`, `jobs`, `applications`, `documents`, `verification_requests`, `video_appointments`, `messages`, `notifications`, `negotiations`)
     - 4 Views created
     - Seed records inserted
6. In the left **Navigator** pane, switch to the **Schemas** tab. Right-click anywhere in the Schemas pane and choose **Refresh All**.
7. You will now see **`helperhub_db`** listed! Expand it to see all tables and views.

---

## 4. Visual Inspection of Tables in MySQL Workbench

1. In the **Schemas** tab on the left, expand `helperhub_db` -> **Tables**.
2. Hover over any table (e.g., `jobs`, `users`, `negotiations`, `employer_profiles`):
   - Click the small **Table Icon** next to the table name (or right-click -> **Select Rows - Limit 1000**).
3. The query editor will display a spreadsheet-style visual grid showing all rows and columns.
4. You can edit cells directly in the grid and click **Apply** at the bottom right to execute updates!

---

## 5. Generating the EER Diagram (Reverse Engineering)
> **Crucial for College Project Reports & Viva Presentation!**  
> Evaluators often ask: *"Show me the ER Diagram / Database Architecture in Workbench."*

1. In MySQL Workbench top menu, click **Database** -> **Reverse Engineer...** (or press `Ctrl + R`).
2. **Parameters**:
   - Stored Connection: Select `Local instance`
   - Hostname: `127.0.0.1` | Port: `3306` | User: `root`
   - Click **Next**.
3. **Connect to DBMS**: It verifies connection. Click **Next**.
4. **Select Schemas**: Check the box for **`helperhub_db`**. Click **Next**.
5. **Retrieve Objects**: Click **Next**.
6. **Select Objects to Reverse Engineer**: Ensure **Import MySQL Table Objects** is checked. Click **Execute**.
7. **Results**: Click **Next** -> Click **Finish**.
8. **Result**: MySQL Workbench opens the visual **EER Diagram Canvas**!
   - You will see all 11 tables as interactive boxes.
   - Connector lines display **Foreign Key Relationships** (1-to-many, 1-to-1).
   - Drag tables to arrange them neatly.
9. **Export Diagram for Project Report**:
   - In Workbench menu: **File** -> **Export** -> **Export as PDF...** or **Export as Image (PNG)...**
   - Save the image and paste it directly into your project report document!

---

## 6. Demonstration Queries (`workbench_queries.sql`)

Open `workbench_queries.sql` in MySQL Workbench to run pre-built analytical queries:

### Query 1: Open Jobs with Company Branding
```sql
USE `helperhub_db`;

SELECT 
    j.id AS job_id,
    j.title AS job_title,
    COALESCE(NULLIF(j.company_name, ''), ep.company_or_household, u.name) AS company,
    j.category,
    j.city,
    j.salary_range,
    j.work_schedule
FROM jobs j
JOIN users u ON u.id = j.employer_id
LEFT JOIN employer_profiles ep ON ep.user_id = u.id
WHERE j.status = 'open';
```

### Query 2: Two-Way Salary Negotiation Rounds
```sql
SELECT 
    n.id AS round_id,
    j.title AS job_title,
    COALESCE(NULLIF(j.company_name, ''), u_emp.name) AS company,
    u_work.name AS candidate,
    n.proposed_by_role,
    n.salary_offer,
    n.work_schedule,
    n.status AS offer_status
FROM negotiations n
JOIN jobs j ON j.id = n.job_id
JOIN users u_emp ON u_emp.id = n.employer_id
JOIN users u_work ON u_work.id = n.worker_id;
```

### Query 3: Admin Verification Queue for Uploaded Documents
```sql
SELECT 
    d.id,
    u.name AS worker_name,
    d.document_type,
    d.original_filename,
    d.status AS review_status,
    d.review_note
FROM documents d
JOIN users u ON u.id = d.worker_id;
```

---

## 7. Syncing Live SQLite Data to MySQL (`export_to_mysql.py`)

If you register new users, post new jobs, or complete negotiations inside the running Flask application (SQLite), you can export the latest live data to MySQL anytime:

```bash
python export_to_mysql.py
```

This generates `helperhub_export.sql`. Simply open `helperhub_export.sql` in MySQL Workbench and click **⚡ Execute** to update MySQL with the newest records.

---

## 8. Summary of Demo Credentials in MySQL

| Role | Email | Password | Description |
|---|---|---|---|
| **Admin** | `admin@example.test` | `DemoAdmin123!` | System administrator & document reviewer |
| **Worker** | `worker@example.test` | `DemoWorker123!` | Ramesh Sharma (Verified cook & housekeeper) |
| **Employer** | `employer@example.test` | `DemoEmployer123!` | Anjali Gupta (Household employer) |
| **Company** | `hr@apexfacility.test` | `DemoEmployer123!` | Apex Facility & Staffing Services Pvt Ltd |
