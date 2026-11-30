-- Development seed data
-- Inserts initial test users and sample messages for local testing.

INSERT INTO users (username, display_name) VALUES
    ('alice', 'Alice Tan'),
    ('bob', 'Bob Lim');

-- Sample messages in room '1:2'
-- Message 1: from alice to bob, marked delivered (TRUE)
-- Message 2: from bob to alice, marked undelivered (FALSE)
INSERT INTO messages (sender_id, recipient_id, room_id, content, delivered) VALUES
    (1, 2, '1:2', 'Hey Bob, welcome to Relay!', TRUE),
    (2, 1, '1:2', 'Thanks Alice! Checking out the real-time messages.', FALSE);
