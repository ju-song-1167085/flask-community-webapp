USE eventbridge;

INSERT INTO users (username, email, password_hash, first_name, last_name, location, role, status) VALUES
-- Administrators (2)
('sarahj', 'sarah.johnson@eventbridge.com', '$2b$12$SHDc0qEA2fbn3wJUYUMI4.XqZ6UUsg/TIJKRp.Pb5PUjuwYNz2Oeq', 'Sarah', 'Johnson', 'Christchurch', 'admin', 'active'),
('mchen', 'michael.chen@eventbridge.com', '$2b$12$7Xc1QSXJdmP9K6XvjubsO.JTPrYni5iBAU0DYI0fHGSvbZrx1J.Ua', 'Michael', 'Chen', 'Queenstown', 'admin', 'active'),

-- Volunteers (10)
('johnsmith', 'john.smith@email.com', '$2b$12$HPIVO609681md3yKDwzPD.QZ64NbM4ewBYEadnUSRyeeRQxFBTcWe', 'John', 'Smith', 'Christchurch', 'volunteer', 'active'),
('emmaw', 'emma.wilson@email.com', '$2b$12$BBQX77hqDIQbBfXDQG257O0b7mtNOUzwKxfBfTkrxjSKpFPjMs3mm', 'Emma', 'Wilson', 'Dunedin', 'volunteer', 'active'),
('jbrown92', 'james.brown@email.com', '$2b$12$avKCltpP3wUj12Zl063AtuJnOZiaegkTjEHRgK0PoDJ9rBfNRehyK', 'James', 'Brown', 'Nelson', 'volunteer', 'active'),
('olivlad', 'olivia.davis@email.com', '$2b$12$5SOK3SqvVnE73WaZ9chEHeR5aDRT54SIFv14l7HFvCl2pAXND3eSK', 'Olivia', 'Davis', 'Queenstown', 'volunteer', 'active'),
('will_jones', 'william.jones@email.com', '$2b$12$zWtSfMDzAtt.0qOs8oHVtuQ92vAXH6yfU8/eFfSRBcB1.cj2Ehls6', 'William', 'Jones', 'Tekapo', 'volunteer', 'active'),
('sophiag', 'sophia.garcia@email.com', '$2b$12$51W4y8OwAqN/SZy82XQpdOgnQUoNd.uA//mbQ6zrAQ7ynKa3yivPm', 'Sophia', 'Garcia', 'Christchurch', 'volunteer', 'active'),
('lucasm', 'lucas.miller@email.com', '$2b$12$80jd/rqWuv8Rp5SP3p/wOunHzoVz9dvft6RlX5UcAd9B8RzP3mSLK', 'Lucas', 'Miller', 'Dunedin', 'volunteer', 'active'),
('mia_a', 'mia.anderson@email.com', '$2b$12$.l8Sq1AyqkTVUnGPcoRHxugC3C7tuAt5rp9wvCOncw5W/OzBniTGi', 'Mia', 'Anderson', 'Nelson', 'volunteer', 'active'),
('noaht', 'noah.taylor@email.com', '$2b$12$SMFBGlb.O3pIefEpLb/Au.K4xV3BACgSaSgZ0cJY4ynidqnNlJnz.', 'Noah', 'Taylor', 'Queenstown', 'volunteer', 'active'),
('ava2025', 'ava.thomas@email.com', '$2b$12$xJ2kWV1cGyapjWERmo0dbeOfRWmc8Z0O57C0cC6blmiFNXabFqCP2', 'Ava', 'Thomas', 'Tekapo', 'volunteer', 'active'),

-- Participants (10)
('ethanm', 'ethan.moore@email.com', '$2b$12$x3t/5imU/NcfKcSifExYzuwuKPUVurMCuDCPqgsiPVT0oJ9yGyWHK', 'Ethan', 'Moore', 'Christchurch', 'participant', 'active'),
('bella_m', 'isabella.martin@email.com', '$2b$12$kPwPpYoJqRmmVxFKg81Iw.6vXoop1oPosNBPmGdylpfRBbmouCPEa', 'Isabella', 'Martin', 'Dunedin', 'participant', 'active'),
('masonlee', 'mason.lee@email.com', '$2b$12$LaEyZBsAbIpvJDZpXoacKO9hrv9Ubj4D4XpbPJbf9pryFOXzjTZkm', 'Mason', 'Lee', 'Nelson', 'participant', 'active'),
('charlotte_w', 'charlotte.white@email.com', '$2b$12$o0luRifUKunOSErU.6gK.Oe6.bMJ6TFQlaGhuP5x5MDvl2yY/SaM6', 'Charlotte', 'White', 'Queenstown', 'participant', 'active'),
('jacobh', 'jacob.harris@email.com', '$2b$12$aZfuLljqqFh6jNEMU4JYa.sIfE3G4.ynDFRwiSj.rx1aKcNjaqxuy', 'Jacob', 'Harris', 'Tekapo', 'participant', 'active'),
('amella.c', 'amelia.clark@email.com', '$2b$12$5P12kOjbeSj81RM1XMI7t.KJUiJS7j/ng4LeY5FCXRcXjhnhGrnsK', 'Amelia', 'Clark', 'Christchurch', 'participant', 'active'),
('danlewis', 'daniel.lewis@email.com', '$2b$12$4Kyc3QJNd.3.AbdS6u3iEe84/4zzqyWZw3.yopxidaMS7LKNMhqaC', 'Daniel', 'Lewis', 'Dunedin', 'participant', 'active'),
('emilywalker', 'emily.walker@email.com', '$2b$12$iilbY8n3Jg9WiJWa2mgfjuvuuMP/a/NadgZHeH3RJjoceujJsfVw2', 'Emily', 'Walker', 'Nelson', 'participant', 'active'),
('alexhall', 'alexander.hall@email.com', '$2b$12$RIeZCJb9hE7j/ESgwWZJk.5OBpKkPxXxA7HpAnfSgDtiBMUAvgKRC', 'Alexander', 'Hall', 'Queenstown', 'participant', 'active'),
('gracey', 'grace.young@email.com', '$2b$12$acgDCO.0UPY63jGRxtTrruVUJQ6Jhzusciinn89W0GsSBZvZrwHoC', 'Grace', 'Young', 'Tekapo', 'participant', 'active');

-- =============================================
-- Insert Events (5 past, 5 future)
-- =============================================

INSERT INTO events (event_title, event_description, event_type, event_location, event_date, event_time, max_participants, status) VALUES
-- Past Events (July 2025)
('Christchurch Central Run', 'Weekly community 5km run around beautiful Christchurch Central. All fitness levels welcome!', '5km Run', 'Christchurch Central, Christchurch', '2025-07-05', '07:00:00', 100, 'completed'),
('Queenstown Lakefront Walk', 'Scenic 10km walk along Queenstown lakefront. Perfect for families and beginners.', '10km Walk', 'Lake Wakatipu, Queenstown', '2025-07-12', '08:00:00', 80, 'completed'),
('Nelson Mountain Cycling', 'Group cycling session through Nelson hills. Bring your own bike and helmet.', 'Cycling', 'Nelson Hills, Nelson', '2025-07-19', '06:30:00', 50, 'completed'),
('Dunedin Sunrise Run', 'Early morning 5km run with stunning harbour views in Dunedin.', '5km Run', 'Dunedin Harbour, Dunedin', '2025-07-26', '06:45:00', 120, 'completed'),
('Tekapo Starlight Walk', 'Relaxed evening walk around beautiful Lake Tekapo.', 'Park Walk', 'Lake Tekapo, Tekapo', '2025-08-02', '19:00:00', 60, 'completed'),

-- Future Events (August-September 2025)
('Spring Run Christchurch', 'Celebrate spring with our special 5km run around Christchurch.', '5km Run', 'Hagley Park, Christchurch', '2025-08-23', '07:00:00', 100, 'scheduled'),
('Queenstown Adventure Walk', 'Beautiful 10km adventure walk around Queenstown with mountain views.', '10km Walk', 'Queenstown Gardens, Queenstown', '2025-08-30', '08:00:00', 75, 'scheduled'),
('Nelson Coastal Cycling', 'Advanced cycling route through Nelson coastal roads.', 'Cycling', 'Nelson Waterfront, Nelson', '2025-09-06', '06:30:00', 40, 'scheduled'),
('Fathers Day Run Dunedin', 'Special Fathers Day 5km run in Dunedin. Bring your dad for free!', '5km Run', 'Dunedin Botanic Garden, Dunedin', '2025-09-07', '07:30:00', 150, 'scheduled'),
('Tekapo Spring Walk', 'Leisurely walk around Lake Tekapo to see lupins in bloom.', 'Park Walk', 'Lake Tekapo Village, Tekapo', '2025-09-14', '09:00:00', 80, 'scheduled');

-- =============================================
-- Insert Event Participants (registrations)
-- =============================================

INSERT INTO event_participants (user_id, event_id, status) VALUES
-- Past event registrations (Events 1-5)
(13, 1, 'attended'), (14, 1, 'attended'), (15, 1, 'attended'), (16, 1, 'attended'), (17, 1, 'attended'),  -- Event 1: 5 participants
(18, 2, 'attended'), (19, 2, 'attended'), (20, 2, 'attended'), (21, 2, 'attended'), (22, 2, 'attended'),  -- Event 2: 5 participants
(13, 3, 'attended'), (14, 3, 'attended'), (15, 3, 'attended'),                                          -- Event 3: 3 participants
(16, 4, 'attended'), (17, 4, 'attended'), (18, 4, 'attended'), (19, 4, 'attended'),                    -- Event 4: 4 participants
(20, 5, 'attended'), (21, 5, 'attended'), (22, 5, 'attended'),                                          -- Event 5: 3 participants

-- Future event registrations (Events 6-10)
(13, 6, 'registered'), (14, 6, 'registered'), (15, 6, 'registered'), (16, 6, 'registered'),           -- Event 6: 4 participants
(17, 7, 'registered'), (18, 7, 'registered'), (19, 7, 'registered'),                                  -- Event 7: 3 participants
(20, 8, 'registered'), (21, 8, 'registered'),                                                          -- Event 8: 2 participants
(22, 9, 'registered'), (13, 9, 'registered'), (14, 9, 'registered'),                                  -- Event 9: 3 participants
(15, 10, 'registered'), (16, 10, 'registered');                                                        -- Event 10: 2 participants

-- =============================================
-- Insert Event Volunteer Roles (with current_count = 0 initially)
-- =============================================

INSERT INTO event_volunteer_roles (event_id, role_name, role_description, required_count) VALUES
-- Event 1 needs (Christchurch Run)
(1, 'Event Coordinator', 'Oversees the entire event on the day, ensures safety protocols are followed, and resolves any on-site issues.', 1),
(1, 'Registration Assistant', 'Welcomes participants, checks them in, and helps with new registrations.', 2),
(1, 'Course Marshal', 'Positioned along the course to guide participants, cheer them on, and report any incidents.', 3),
(1, 'Timekeeper', 'Records finish times for participants, either manually or with basic timing software.', 1),

-- Event 2 needs (Queenstown Walk)
(2, 'Event Coordinator', 'Oversees the entire event on the day, ensures safety protocols are followed, and resolves any on-site issues.', 1),
(2, 'Registration Assistant', 'Welcomes participants, checks them in, and helps with new registrations.', 2),
(2, 'Tail Walker/Cyclist', 'Walks or cycles behind the last participant to ensure no one is left behind and everyone returns safely.', 1),

-- Event 3 needs (Nelson Cycling)
(3, 'Event Coordinator', 'Oversees the entire event on the day, ensures safety protocols are followed, and resolves any on-site issues.', 1),
(3, 'Bike Marshal', 'Guides cyclists at key points, helps manage spacing, and ensures route safety (for cycling events).', 2),
(3, 'Course Marshal', 'Positioned along the course to guide participants, cheer them on, and report any incidents.', 2),

-- Event 4 needs (Dunedin Run)
(4, 'Event Coordinator', 'Oversees the entire event on the day, ensures safety protocols are followed, and resolves any on-site issues.', 1),
(4, 'Registration Assistant', 'Welcomes participants, checks them in, and helps with new registrations.', 3),
(4, 'Course Marshal', 'Positioned along the course to guide participants, cheer them on, and report any incidents.', 4),
(4, 'Timekeeper', 'Records finish times for participants, either manually or with basic timing software.', 1),

-- Event 5 needs (Tekapo Walk)
(5, 'Event Coordinator', 'Oversees the entire event on the day, ensures safety protocols are followed, and resolves any on-site issues.', 1),
(5, 'Registration Assistant', 'Welcomes participants, checks them in, and helps with new registrations.', 2),
(5, 'Tail Walker/Cyclist', 'Walks or cycles behind the last participant to ensure no one is left behind and everyone returns safely.', 1),

-- Event 6 needs (Spring Run)
(6, 'Event Coordinator', 'Oversees the entire event on the day, ensures safety protocols are followed, and resolves any on-site issues.', 1),
(6, 'Registration Assistant', 'Welcomes participants, checks them in, and helps with new registrations.', 2),
(6, 'Course Marshal', 'Positioned along the course to guide participants, cheer them on, and report any incidents.', 3),
(6, 'Timekeeper', 'Records finish times for participants, either manually or with basic timing software.', 1),

-- Event 7 needs (Queenstown Adventure)
(7, 'Event Coordinator', 'Oversees the entire event on the day, ensures safety protocols are followed, and resolves any on-site issues.', 1),
(7, 'Registration Assistant', 'Welcomes participants, checks them in, and helps with new registrations.', 2),
(7, 'Tail Walker/Cyclist', 'Walks or cycles behind the last participant to ensure no one is left behind and everyone returns safely.', 1),

-- Event 8 needs (Nelson Coastal Cycling)
(8, 'Event Coordinator', 'Oversees the entire event on the day, ensures safety protocols are followed, and resolves any on-site issues.', 1),
(8, 'Bike Marshal', 'Guides cyclists at key points, helps manage spacing, and ensures route safety (for cycling events).', 3),
(8, 'Course Marshal', 'Positioned along the course to guide participants, cheer them on, and report any incidents.', 2),

-- Event 9 needs (Fathers Day Run)
(9, 'Event Coordinator', 'Oversees the entire event on the day, ensures safety protocols are followed, and resolves any on-site issues.', 1),
(9, 'Registration Assistant', 'Welcomes participants, checks them in, and helps with new registrations.', 3),
(9, 'Course Marshal', 'Positioned along the course to guide participants, cheer them on, and report any incidents.', 4),
(9, 'Timekeeper', 'Records finish times for participants, either manually or with basic timing software.', 1),

-- Event 10 needs (Tekapo Spring Walk)
(10, 'Event Coordinator', 'Oversees the entire event on the day, ensures safety protocols are followed, and resolves any on-site issues.', 1),
(10, 'Registration Assistant', 'Welcomes participants, checks them in, and helps with new registrations.', 2),
(10, 'Tail Walker/Cyclist', 'Walks or cycles behind the last participant to ensure no one is left behind and everyone returns safely.', 1);

-- =============================================
-- Insert Volunteer Signups
-- =============================================

INSERT INTO event_volunteers (user_id, event_id, event_role_id, status) VALUES
-- Past events volunteer signups (confirmed)
(3, 1, 1, 'confirmed'), (4, 1, 2, 'confirmed'), (5, 1, 3, 'confirmed'),      -- Event 1
(6, 2, 5, 'confirmed'), (7, 2, 6, 'confirmed'), (8, 2, 7, 'confirmed'),      -- Event 2
(9, 3, 8, 'confirmed'), (10, 3, 9, 'confirmed'), (11, 3, 10, 'confirmed'),   -- Event 3
(3, 4, 11, 'confirmed'), (4, 4, 12, 'confirmed'), (5, 4, 13, 'confirmed'),   -- Event 4
(7, 5, 15, 'confirmed'), (8, 5, 16, 'confirmed'), (9, 5, 17, 'confirmed'),   -- Event 5

-- Future events volunteer signups (applied/confirmed)
(10, 6, 18, 'confirmed'), (11, 6, 19, 'confirmed'), (12, 6, 20, 'confirmed'), -- Event 6
(3, 7, 22, 'confirmed'), (4, 7, 23, 'confirmed'), (5, 7, 24, 'confirmed'),    -- Event 7
(6, 8, 25, 'confirmed'), (7, 8, 26, 'confirmed'), (8, 8, 27, 'confirmed'),    -- Event 8
(9, 9, 28, 'confirmed'), (10, 9, 29, 'confirmed'), (11, 9, 30, 'confirmed'),  -- Event 9
(12, 10, 31, 'confirmed'), (3, 10, 32, 'confirmed'), (4, 10, 33, 'confirmed'); -- Event 10


UPDATE event_volunteer_roles 
SET current_count = (
    SELECT COUNT(*) 
    FROM event_volunteers 
    WHERE event_volunteers.event_role_id = event_volunteer_roles.event_role_id 
    AND event_volunteers.status IN ('applied', 'confirmed', 'attended')
)
WHERE event_role_id > 0;
-- =============================================
-- Insert Race Results (past events only)
-- =============================================

INSERT INTO race_results (event_id, participation_id, start_time, end_time, race_rank, source) VALUES
-- Event 1 results (Christchurch 5km run)
(1, 1, '2025-07-05 07:00:00', '2025-07-05 07:23:45', 1, 'timekeeper_upload'),
(1, 2, '2025-07-05 07:00:00', '2025-07-05 07:25:12', 2, 'timekeeper_upload'),
(1, 3, '2025-07-05 07:00:00', '2025-07-05 07:26:33', 3, 'timekeeper_upload'),
(1, 4, '2025-07-05 07:00:00', '2025-07-05 07:28:10', 4, 'timekeeper_upload'),
(1, 5, '2025-07-05 07:00:00', '2025-07-05 07:30:22', 5, 'timekeeper_upload'),

-- Event 2 results (Queenstown 10km walk)
(2, 6, '2025-07-12 08:00:00', '2025-07-12 09:15:30', 1, 'volunteer_upload'),
(2, 7, '2025-07-12 08:00:00', '2025-07-12 09:18:45', 2, 'volunteer_upload'),
(2, 8, '2025-07-12 08:00:00', '2025-07-12 09:22:10', 3, 'volunteer_upload'),
(2, 9, '2025-07-12 08:00:00', '2025-07-12 09:25:55', 4, 'volunteer_upload'),
(2, 10, '2025-07-12 08:00:00', '2025-07-12 09:30:20', 5, 'volunteer_upload'),

-- Event 3 results (Nelson cycling)
(3, 11, '2025-07-19 06:30:00', '2025-07-19 07:45:30', 1, 'csv_upload'),
(3, 12, '2025-07-19 06:30:00', '2025-07-19 07:48:15', 2, 'csv_upload'),
(3, 13, '2025-07-19 06:30:00', '2025-07-19 07:52:40', 3, 'csv_upload'),

-- Event 4 results (Dunedin 5km run)
(4, 14, '2025-07-26 06:45:00', '2025-07-26 07:08:30', 1, 'timekeeper_upload'),
(4, 15, '2025-07-26 06:45:00', '2025-07-26 07:10:15', 2, 'timekeeper_upload'),
(4, 16, '2025-07-26 06:45:00', '2025-07-26 07:12:45', 3, 'timekeeper_upload'),
(4, 17, '2025-07-26 06:45:00', '2025-07-26 07:15:20', 4, 'timekeeper_upload'),

-- Event 5 results (Tekapo walk)
(5, 18, '2025-08-02 19:00:00', '2025-08-02 20:25:10', 1, 'manual_entry'),
(5, 19, '2025-08-02 19:00:00', '2025-08-02 20:28:30', 2, 'manual_entry'),
(5, 20, '2025-08-02 19:00:00', '2025-08-02 20:32:45', 3, 'manual_entry');

-- =============================================
-- Data Summary and Verification
-- =============================================

SELECT 'eventbridge database populated successfully - No triggers version!' AS message;

-- Verification queries
SELECT 'Users:' AS info, 
       COUNT(*) AS total,
       SUM(CASE WHEN role = 'admin' THEN 1 ELSE 0 END) AS admins,
       SUM(CASE WHEN role = 'volunteer' THEN 1 ELSE 0 END) AS volunteers,
       SUM(CASE WHEN role = 'participant' THEN 1 ELSE 0 END) AS participants
FROM users;

SELECT 'Events:' AS info,
       COUNT(*) AS total,
       SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) AS completed,
       SUM(CASE WHEN status = 'scheduled' THEN 1 ELSE 0 END) AS scheduled
FROM events;

SELECT 'Registrations:' AS info,
       COUNT(*) AS total,
       SUM(CASE WHEN status = 'attended' THEN 1 ELSE 0 END) AS attended,
       SUM(CASE WHEN status = 'registered' THEN 1 ELSE 0 END) AS registered
FROM event_participants;

SELECT 'Volunteer Roles:' AS info,
       COUNT(*) AS total_roles,
       SUM(required_count) AS total_positions_needed,
       SUM(current_count) AS total_filled
FROM event_volunteer_roles;

SELECT 'Volunteer Signups:' AS info,
       COUNT(*) AS total
FROM event_volunteers;

SELECT 'Race Results:' AS info,
       COUNT(*) AS total
FROM race_results;

SELECT 'Current Count Verification:' AS info;
SELECT 
    event_role_id,
    role_name,
    required_count,
    current_count,
    (required_count - current_count) AS still_needed
FROM event_volunteer_roles 
ORDER BY event_role_id;