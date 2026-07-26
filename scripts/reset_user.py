import sys
sys.path.insert(0, '.')
import bcrypt
from data.database import get_database
from data.entities.user_entity import UserEntity
from datetime import datetime

db = get_database()
s = db.get_session()

u = s.query(UserEntity).filter(UserEntity.username == 'test').first()
u.is_locked = False
u.failed_login_attempts = 0
u.lock_time = None
new_hash = bcrypt.hashpw('Demo@1234'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
u.password_hash = new_hash
u.updated_at = datetime.now()
s.commit()
print('Password reset to Demo@1234')
s.close()