"""
Seed database with demo data for testing and demonstration.

This script creates:
- Sample providers with different skills
- Sample patients across a geographic area
- Sample encounters for optimization testing
"""

import random
from datetime import date, time, timedelta
from sqlalchemy.orm import Session
from app.core.database import engine, SessionLocal
from app.models import Patient, Provider, EncounterType, ScheduledEncounter
from app.models.encounter import EncounterStatus

# San Francisco Bay Area coordinates
SF_CENTER = (37.7749, -122.4194)
COORD_SPREAD = 0.15  # Roughly 10-15 miles spread


def random_coord(center, spread):
    """Generate random coordinate near center."""
    return (
        center[0] + (random.random() - 0.5) * spread,
        center[1] + (random.random() - 0.5) * spread
    )


def seed_providers(db: Session):
    """Create sample providers."""
    providers_data = [
        {"name": "Sarah Chen, PT", "skills": ["PT"], "email": "sarah.chen@health.local"},
        {"name": "Michael Johnson, RN", "skills": ["RN"], "email": "m.johnson@health.local"},
        {"name": "Emily Rodriguez, PT", "skills": ["PT", "OT"], "email": "e.rodriguez@health.local"},
        {"name": "James Wilson, RN", "skills": ["RN"], "email": "j.wilson@health.local"},
        {"name": "Lisa Park, ST", "skills": ["ST"], "email": "l.park@health.local"},
        {"name": "David Kim, RN", "skills": ["RN"], "email": "d.kim@health.local"},
        {"name": "Maria Garcia, OT", "skills": ["OT"], "email": "m.garcia@health.local"},
        {"name": "Robert Brown, PT", "skills": ["PT"], "email": "r.brown@health.local"},
    ]
    
    for data in providers_data:
        lat, lng = random_coord(SF_CENTER, 0.08)  # Providers closer to center
        provider = Provider(
            name=data["name"],
            email=data["email"],
            home_latitude=lat,
            home_longitude=lng,
            skills=data["skills"],
            max_daily_encounters=5,
            shift_start=time(8, 0),
            shift_end=time(18, 0),
            experience_years=random.randint(2, 15),
            is_active=True
        )
        db.add(provider)
    
    db.commit()
    print(f"Created {len(providers_data)} providers")


def seed_patients(db: Session, count: int = 30):
    """Create sample patients."""
    first_names = ["John", "Jane", "Robert", "Mary", "William", "Patricia", "Richard", 
                   "Linda", "Joseph", "Barbara", "Thomas", "Elizabeth", "Charles", "Susan",
                   "Christopher", "Jessica", "Daniel", "Sarah", "Matthew", "Karen"]
    last_names = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller",
                  "Davis", "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez",
                  "Wilson", "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "Martin"]
    
    streets = ["Oak St", "Main St", "Maple Ave", "Pine Rd", "Cedar Ln", "Elm St",
               "Washington Blvd", "Park Ave", "Lake Dr", "Hill Rd", "Valley Way"]
    cities = ["San Francisco", "Oakland", "Berkeley", "Daly City", "San Mateo"]
    
    for i in range(count):
        lat, lng = random_coord(SF_CENTER, COORD_SPREAD)
        name = f"{random.choice(first_names)} {random.choice(last_names)}"
        address = f"{random.randint(100, 9999)} {random.choice(streets)}, {random.choice(cities)}, CA"
        
        # Random time preferences
        start_hour = random.choice([8, 9, 10])
        end_hour = random.choice([16, 17, 18])
        
        patient = Patient(
            name=name,
            address=address,
            latitude=lat,
            longitude=lng,
            preferred_time_start=time(start_hour, 0),
            preferred_time_end=time(end_hour, 0),
            age=random.randint(45, 85),
            mobility_score=random.randint(3, 9),
            days_since_surgery=random.randint(3, 45),
            previous_cancellations=random.choices([0, 0, 0, 1, 1, 2], weights=[40, 25, 15, 10, 7, 3])[0],
            is_active=True
        )
        db.add(patient)
    
    db.commit()
    print(f"Created {count} patients")


def seed_encounters(db: Session, target_date: date = None):
    """Create sample encounters for a date."""
    if target_date is None:
        target_date = date.today() + timedelta(days=1)  # Tomorrow
    
    patients = db.query(Patient).filter(Patient.is_active == True).all()
    encounter_types = db.query(EncounterType).all()
    
    if not patients or not encounter_types:
        print("No patients or encounter types found!")
        return
    
    # Create 15-25 encounters
    num_encounters = random.randint(15, 25)
    selected_patients = random.sample(patients, min(num_encounters, len(patients)))
    
    for patient in selected_patients:
        enc_type = random.choice(encounter_types)
        
        # Count previous visits
        visit_count = db.query(ScheduledEncounter).filter(
            ScheduledEncounter.patient_id == patient.id
        ).count()
        
        encounter = ScheduledEncounter(
            patient_id=patient.id,
            encounter_type_id=enc_type.id,
            scheduled_date=target_date,
            visit_number=visit_count + 1,
            estimated_duration_mins=enc_type.base_duration_mins,
            status=EncounterStatus.SCHEDULED
        )
        db.add(encounter)
    
    db.commit()
    print(f"Created {num_encounters} encounters for {target_date}")


def run_seed():
    """Run all seed functions."""
    db = SessionLocal()
    try:
        # Check if already seeded
        provider_count = db.query(Provider).count()
        if provider_count > 0:
            print(f"Database already has {provider_count} providers. Skipping seed.")
            print("To re-seed, drop and recreate the database.")
            return
        
        print("Seeding database with demo data...")
        seed_providers(db)
        seed_patients(db, count=30)
        seed_encounters(db)
        
        # Also create encounters for the day after tomorrow
        seed_encounters(db, date.today() + timedelta(days=2))
        
        print("\n✅ Database seeded successfully!")
        print("\nTo test the optimizer:")
        print("  1. Start the services: docker-compose up -d")
        print("  2. Open http://localhost:8000/docs")
        print("  3. POST to /api/v1/schedules/generate with tomorrow's date")
        print("  4. GET /api/v1/schedules/{date} to see the optimized schedule")
        
    finally:
        db.close()


if __name__ == "__main__":
    from app.core.database import init_db
    init_db()
    run_seed()


