def test_imports():
    from app.main import app
    from app.models import BusinessProfile, User, VerificationRecord

    assert app.title == "Mahila Udyam Setu"
    assert User.__tablename__ == "users"
    assert BusinessProfile.__tablename__ == "business_profiles"
    assert VerificationRecord.__tablename__ == "verification_records"
