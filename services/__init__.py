"""
服务层模块
提供业务逻辑封装
"""

__version__ = "1.0.0"

from .requirement_service import (
    RequirementService,
    get_requirement_service
)

from .testcase_service import (
    TestCaseService,
    get_testcase_service
)

from .bug_service import (
    BugService,
    get_bug_service
)

from .change_service import (
    ChangeDetectionService,
    get_change_detection_service
)

from .redis_cache import (
    RedisCacheService,
    get_redis_cache_service,
    cached
)

from .audit_service import (
    AuditService,
)

from .backup_service import (
    BackupService,
    get_backup_service,
)

__all__ = [
    "RequirementService",
    "get_requirement_service",
    "TestCaseService",
    "get_testcase_service",
    "BugService",
    "get_bug_service",
    "ChangeDetectionService",
    "get_change_detection_service",
    "RedisCacheService",
    "get_redis_cache_service",
    "cached",
    "AuditService",
    "BackupService",
    "get_backup_service",
]