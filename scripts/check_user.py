import sys
sys.path.insert(0, '.')
from data.database import get_database
from data.entities.user_entity import UserEntity
db = get_database()
s = db.get_session()
u = s.query(UserEntity).filter(UserEntity.username == 'test').first()
print('user:', u.username if u else 'NOT FOUND')
print('locked:', u.is_locked if u else 'N/A')
print('active:', u.is_active if u else 'N/A')
print('attempts:', u.failed_login_attempts if u else 'N/A')
print('lock_time:', u.lock_time if u else 'N/A')
s.close()