-- ============================================================
-- SQL FUNCTIONS FOR OTT PLATFORM
-- Run this script using: source ott_functions.sql
-- ============================================================

USE ott;

-- ============================================================
-- PART 1: DROP EXISTING FUNCTIONS (IF ANY)
-- ============================================================

DROP FUNCTION IF EXISTS fn_get_content_age_rating;
DROP FUNCTION IF EXISTS fn_is_profile_subscribed;
DROP FUNCTION IF EXISTS fn_get_user_total_spending;

-- ============================================================
-- PART 2: CREATE FUNCTIONS
-- ============================================================

-- FUNCTION 1: Returns a simplified age rating based on content's average rating.
DELIMITER //
CREATE FUNCTION fn_get_content_age_rating(p_content_id INT)
RETURNS VARCHAR(50)
READS SQL DATA
BEGIN
    DECLARE v_avg_rating DECIMAL(3,2);
    DECLARE v_age_rating VARCHAR(50);
    
    -- Get the current Content_Rating from the 'content' table
    SELECT Content_Rating INTO v_avg_rating
    FROM content
    WHERE Content_Id = p_content_id;
    
    -- Determine the age-appropriate rating logic
    IF v_avg_rating IS NULL OR v_avg_rating = 0.00 THEN
        SET v_age_rating = 'Unrated';
    ELSEIF v_avg_rating >= 4.5 THEN
        SET v_age_rating = 'U/A 16+'; -- Mature content (Excellent)
    ELSEIF v_avg_rating >= 3.5 THEN
        SET v_age_rating = 'U/A 13+'; -- General audience but with caution (Very Good)
    ELSEIF v_avg_rating >= 2.5 THEN
        SET v_age_rating = 'U';       -- Universal (Good)
    ELSE
        SET v_age_rating = 'A';       -- Adult (Poorly rated)
    END IF;
    
    RETURN v_age_rating;
END//
DELIMITER ;

-- ------------------------------------------------------------

-- FUNCTION 2: Checks if the user owning a specific profile currently has an active subscription.
DELIMITER //
CREATE FUNCTION fn_is_profile_subscribed(p_profile_id INT)
RETURNS BOOLEAN
READS SQL DATA
BEGIN
    DECLARE v_is_subscribed BOOLEAN;
    
    SELECT 
        CASE 
            WHEN u.Subscription_End_Date >= CURDATE() THEN TRUE
            ELSE FALSE
        END INTO v_is_subscribed
    FROM users u
    JOIN profiles p ON u.User_Id = p.User_Id
    WHERE p.Profile_Id = p_profile_id;
    
    RETURN v_is_subscribed;
END//
DELIMITER ;

-- ------------------------------------------------------------

-- FUNCTION 3: Calculates the total amount a specific user has spent on the platform.
DELIMITER //
CREATE FUNCTION fn_get_user_total_spending(p_user_id INT)
RETURNS DECIMAL(10,2)
READS SQL DATA
BEGIN
    DECLARE v_total_spent DECIMAL(10,2);
    
    SELECT COALESCE(SUM(Amount), 0.00) INTO v_total_spent
    FROM payment_history
    WHERE User_Id = p_user_id;
    
    RETURN v_total_spent;
END//
DELIMITER ;

-- ============================================================
-- PART 3: VERIFICATION QUERIES
-- Run these after sourcing the file to test the functions.
-- ============================================================

SELECT '✅ Functions created successfully. Running verification queries...' AS Status;

-- 1. Test Content Age Rating (Content 1: '3 Idiots')
SELECT 
    c.Title, 
    c.Content_Rating, 
    fn_get_content_age_rating(c.Content_Id) AS Calculated_Age_Rating
FROM content c 
WHERE c.Content_Id = 1;

-- 2. Test Profile Subscription Status (Profile 1 belongs to User 1 - Active)
SELECT 
    p.Name AS Profile_Name,
    u.Subscription_End_Date,
    fn_is_profile_subscribed(p.Profile_Id) AS Is_Active
FROM profiles p
JOIN users u ON p.User_Id = u.User_Id
WHERE p.Profile_Id = 1;

-- 3. Test User Total Spending (User 1 - check against initial inserts)
SELECT 
    Name AS User_Name,
    fn_get_user_total_spending(User_Id) AS Total_Spent
FROM users
WHERE User_Id = 1;

-- 4. Test User Total Spending (User 2 - check against initial inserts)
SELECT 
    Name AS User_Name,
    fn_get_user_total_spending(User_Id) AS Total_Spent
FROM users
WHERE User_Id = 2;

-- Success message
SELECT '✅ Functions verification complete!' AS Status;