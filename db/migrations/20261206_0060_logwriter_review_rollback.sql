-- Rollback of 0060: take the review.item INSERT grant back from rqa_logwriter.
REVOKE INSERT ON review.item FROM rqa_logwriter;
REVOKE USAGE ON SCHEMA review FROM rqa_logwriter;
