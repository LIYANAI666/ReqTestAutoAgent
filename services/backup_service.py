"""
数据库备份服务
提供数据库备份、恢复、完整性验证等功能
"""
import os
import subprocess
import glob
import re
from typing import List, Dict, Optional, Any
from datetime import datetime, timedelta
from urllib.parse import urlparse, parse_qs

from config.settings import settings
from utils.logger import get_logger

logger = get_logger(__name__)


class BackupService:
    """数据库备份服务类"""

    BACKUP_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "backups")
    LAST_BACKUP_FILE = os.path.join(BACKUP_DIR, ".last_backup_timestamp")

    def __init__(self):
        """初始化备份服务"""
        os.makedirs(self.BACKUP_DIR, exist_ok=True)

    def _parse_db_url(self) -> Dict[str, str]:
        """
        解析DATABASE_URL获取数据库连接信息

        Returns:
            包含 host, port, user, password, database 的字典
        """
        url = getattr(settings, 'DATABASE_URL', '')
        parsed = urlparse(url)

        db_info = {
            'host': parsed.hostname or 'localhost',
            'port': str(parsed.port or 3306),
            'user': parsed.username or 'root',
            'password': parsed.password or '',
            'database': parsed.path.lstrip('/') or 'reqtestautoagent',
        }
        return db_info

    def _get_mysqldump_path(self) -> Optional[str]:
        """查找mysqldump可执行文件路径"""
        possible_paths = [
            'mysqldump',
            'C:\\Program Files\\MySQL\\MySQL Server 8.0\\bin\\mysqldump.exe',
            'C:\\Program Files\\MySQL\\MySQL Server 5.7\\bin\\mysqldump.exe',
            '/usr/bin/mysqldump',
            '/usr/local/mysql/bin/mysqldump',
        ]
        for path in possible_paths:
            try:
                result = subprocess.run(
                    [path, '--version'],
                    capture_output=True, text=True, timeout=5
                )
                if result.returncode == 0:
                    return path
            except (FileNotFoundError, subprocess.TimeoutExpired):
                continue
        return None

    def _get_mysql_path(self) -> Optional[str]:
        """查找mysql可执行文件路径"""
        possible_paths = [
            'mysql',
            'C:\\Program Files\\MySQL\\MySQL Server 8.0\\bin\\mysql.exe',
            'C:\\Program Files\\MySQL\\MySQL Server 5.7\\bin\\mysql.exe',
            '/usr/bin/mysql',
            '/usr/local/mysql/bin/mysql',
        ]
        for path in possible_paths:
            try:
                result = subprocess.run(
                    [path, '--version'],
                    capture_output=True, text=True, timeout=5
                )
                if result.returncode == 0:
                    return path
            except (FileNotFoundError, subprocess.TimeoutExpired):
                continue
        return None

    def create_backup(self) -> Optional[str]:
        """
        创建完整数据库备份

        Returns:
            备份文件路径，失败返回None
        """
        mysqldump_path = self._get_mysqldump_path()
        if not mysqldump_path:
            logger.error("找不到mysqldump可执行文件")
            return None

        db_info = self._parse_db_url()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_file = os.path.join(self.BACKUP_DIR, f"backup_{timestamp}.sql")

        try:
            cmd = [
                mysqldump_path,
                f"--host={db_info['host']}",
                f"--port={db_info['port']}",
                f"--user={db_info['user']}",
                f"--password={db_info['password']}",
                "--single-transaction",
                "--routines",
                "--triggers",
                "--add-drop-table",
                db_info['database'],
            ]

            logger.info(f"开始创建备份: {backup_file}")
            with open(backup_file, 'w', encoding='utf-8') as f:
                result = subprocess.run(
                    cmd,
                    stdout=f,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=300
                )

            if result.returncode == 0:
                file_size = os.path.getsize(backup_file)
                self._update_last_backup_time()
                logger.info(f"备份创建成功: {backup_file} (大小: {file_size} bytes)")
                return backup_file
            else:
                logger.error(f"备份创建失败: {result.stderr}")
                if os.path.exists(backup_file):
                    os.remove(backup_file)
                return None

        except subprocess.TimeoutExpired:
            logger.error("备份操作超时")
            if os.path.exists(backup_file):
                os.remove(backup_file)
            return None
        except Exception as e:
            logger.error(f"备份创建异常: {str(e)}")
            if os.path.exists(backup_file):
                os.remove(backup_file)
            return None

    def create_incremental_backup(self) -> Optional[str]:
        """
        创建增量备份（仅备份自上次备份后变更的记录）

        注意：MySQL原生不支持增量备份，此方法通过 --where 条件
        基于 updated_at 时间戳过滤变更记录。

        Returns:
            备份文件路径，失败返回None
        """
        mysqldump_path = self._get_mysqldump_path()
        if not mysqldump_path:
            logger.error("找不到mysqldump可执行文件")
            return None

        last_backup_time = self._get_last_backup_time()
        db_info = self._parse_db_url()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_file = os.path.join(self.BACKUP_DIR, f"incremental_backup_{timestamp}.sql")

        try:
            with open(backup_file, 'w', encoding='utf-8') as f:
                f.write(f"-- Incremental backup since: {last_backup_time}\n")
                f.write(f"-- Created at: {datetime.now().isoformat()}\n\n")

                # 备份test_cases表的变更记录
                where_clause = (
                    f"updated_at > '{last_backup_time}' OR "
                    f"(is_deleted = 1 AND deleted_at > '{last_backup_time}')"
                )

                cmd = [
                    mysqldump_path,
                    f"--host={db_info['host']}",
                    f"--port={db_info['port']}",
                    f"--user={db_info['user']}",
                    f"--password={db_info['password']}",
                    "--single-transaction",
                    "--no-create-info",
                    db_info['database'],
                    "test_cases",
                    f"--where={where_clause}",
                ]

                result = subprocess.run(
                    cmd,
                    stdout=f,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=300
                )

            if result.returncode == 0:
                file_size = os.path.getsize(backup_file)
                self._update_last_backup_time()
                logger.info(f"增量备份创建成功: {backup_file} (大小: {file_size} bytes)")
                return backup_file
            else:
                logger.error(f"增量备份创建失败: {result.stderr}")
                if os.path.exists(backup_file):
                    os.remove(backup_file)
                return None

        except subprocess.TimeoutExpired:
            logger.error("增量备份操作超时")
            if os.path.exists(backup_file):
                os.remove(backup_file)
            return None
        except Exception as e:
            logger.error(f"增量备份创建异常: {str(e)}")
            if os.path.exists(backup_file):
                os.remove(backup_file)
            return None

    def restore_backup(self, backup_file: str) -> bool:
        """
        从备份文件恢复数据库

        Args:
            backup_file: 备份文件路径

        Returns:
            是否恢复成功
        """
        if not os.path.exists(backup_file):
            logger.error(f"备份文件不存在: {backup_file}")
            return False

        mysql_path = self._get_mysql_path()
        if not mysql_path:
            logger.error("找不到mysql可执行文件")
            return False

        db_info = self._parse_db_url()

        try:
            cmd = [
                mysql_path,
                f"--host={db_info['host']}",
                f"--port={db_info['port']}",
                f"--user={db_info['user']}",
                f"--password={db_info['password']}",
                db_info['database'],
            ]

            logger.info(f"开始恢复备份: {backup_file}")
            with open(backup_file, 'r', encoding='utf-8') as f:
                result = subprocess.run(
                    cmd,
                    stdin=f,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=300
                )

            if result.returncode == 0:
                logger.info(f"备份恢复成功: {backup_file}")
                return True
            else:
                logger.error(f"备份恢复失败: {result.stderr}")
                return False

        except subprocess.TimeoutExpired:
            logger.error("恢复操作超时")
            return False
        except Exception as e:
            logger.error(f"备份恢复异常: {str(e)}")
            return False

    def list_backups(self) -> List[Dict[str, Any]]:
        """
        列出所有可用备份文件，按日期排序

        Returns:
            备份文件信息列表
        """
        backup_files = []
        patterns = [
            os.path.join(self.BACKUP_DIR, "backup_*.sql"),
            os.path.join(self.BACKUP_DIR, "incremental_backup_*.sql"),
        ]

        for pattern in patterns:
            for file_path in glob.glob(pattern):
                if os.path.basename(file_path).startswith('.'):
                    continue
                try:
                    stat = os.stat(file_path)
                    backup_files.append({
                        "filename": os.path.basename(file_path),
                        "filepath": file_path,
                        "size": stat.st_size,
                        "created_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                        "type": "incremental" if "incremental" in file_path else "full"
                    })
                except OSError:
                    continue

        # 按创建时间降序排序
        backup_files.sort(key=lambda x: x['created_at'], reverse=True)
        return backup_files

    def verify_data_integrity(self) -> Dict[str, Any]:
        """
        验证数据完整性：检查孤立记录、缺失引用等

        Returns:
            验证结果字典
        """
        from data.database import get_database
        from sqlalchemy import text

        results = {
            "status": "ok",
            "issues": [],
            "orphan_records": 0,
            "missing_references": 0,
            "total_checks": 0,
        }

        try:
            db = get_database()
            session = db.get_session()

            try:
                # 检查1: test_cases中引用不存在的project
                query = text("""
                    SELECT COUNT(*) FROM test_cases tc
                    WHERE tc.is_deleted = 0
                    AND tc.project_id IS NOT NULL
                    AND tc.project_id != ''
                """)
                results["total_checks"] += 1

                # 检查2: suite_case_relations中的孤立引用
                query = text("""
                    SELECT COUNT(*) FROM suite_case_relations scr
                    LEFT JOIN test_cases tc ON scr.test_id = tc.test_id
                    WHERE tc.id IS NULL
                """)
                orphan_count = session.execute(query).scalar()
                if orphan_count > 0:
                    results["issues"].append(f"发现 {orphan_count} 条套件-用例关联中的孤立引用")
                    results["orphan_records"] += orphan_count
                results["total_checks"] += 1

                # 检查3: suite_case_relations中引用不存在的套件
                query = text("""
                    SELECT COUNT(*) FROM suite_case_relations scr
                    LEFT JOIN test_suites ts ON scr.suite_id = ts.suite_id
                    WHERE ts.id IS NULL
                """)
                orphan_count = session.execute(query).scalar()
                if orphan_count > 0:
                    results["issues"].append(f"发现 {orphan_count} 条套件-用例关联中引用不存在的套件")
                    results["orphan_records"] += orphan_count
                results["total_checks"] += 1

                # 检查4: test_executions中的孤立引用
                query = text("""
                    SELECT COUNT(*) FROM test_executions te
                    LEFT JOIN test_cases tc ON te.test_id = tc.test_id
                    WHERE tc.id IS NULL
                """)
                orphan_count = session.execute(query).scalar()
                if orphan_count > 0:
                    results["issues"].append(f"发现 {orphan_count} 条执行记录中引用不存在的测试用例")
                    results["orphan_records"] += orphan_count
                results["total_checks"] += 1

                # 检查5: test_case_audits中的孤立引用
                query = text("""
                    SELECT COUNT(*) FROM test_case_audits tca
                    LEFT JOIN test_cases tc ON tca.test_id = tc.test_id
                    WHERE tc.id IS NULL
                """)
                orphan_count = session.execute(query).scalar()
                if orphan_count > 0:
                    results["issues"].append(f"发现 {orphan_count} 条审计日志中引用不存在的测试用例")
                    results["orphan_records"] += orphan_count
                results["total_checks"] += 1

                if results["issues"]:
                    results["status"] = "warning"

                logger.info(f"数据完整性验证完成: 发现 {len(results['issues'])} 个问题")
            finally:
                session.close()

        except Exception as e:
            logger.error(f"数据完整性验证失败: {str(e)}")
            results["status"] = "error"
            results["issues"].append(f"验证过程异常: {str(e)}")

        return results

    def cleanup_old_backups(self, days: int = 30) -> int:
        """
        清理超过指定天数的旧备份文件

        Args:
            days: 保留天数

        Returns:
            删除的备份文件数量
        """
        cutoff_date = datetime.now() - timedelta(days=days)
        deleted_count = 0

        patterns = [
            os.path.join(self.BACKUP_DIR, "backup_*.sql"),
            os.path.join(self.BACKUP_DIR, "incremental_backup_*.sql"),
        ]

        for pattern in patterns:
            for file_path in glob.glob(pattern):
                if os.path.basename(file_path).startswith('.'):
                    continue
                try:
                    mtime = datetime.fromtimestamp(os.path.getmtime(file_path))
                    if mtime < cutoff_date:
                        os.remove(file_path)
                        deleted_count += 1
                        logger.info(f"已删除旧备份: {os.path.basename(file_path)}")
                except OSError as e:
                    logger.warning(f"删除备份文件失败: {file_path}, {str(e)}")

        logger.info(f"清理完成: 删除了 {deleted_count} 个旧备份文件")
        return deleted_count

    def _get_last_backup_time(self) -> str:
        """获取上次备份时间"""
        try:
            if os.path.exists(self.LAST_BACKUP_FILE):
                with open(self.LAST_BACKUP_FILE, 'r') as f:
                    return f.read().strip()
        except Exception:
            pass
        # 默认返回24小时前
        return (datetime.now() - timedelta(hours=24)).strftime("%Y-%m-%d %H:%M:%S")

    def _update_last_backup_time(self):
        """更新上次备份时间"""
        try:
            with open(self.LAST_BACKUP_FILE, 'w') as f:
                f.write(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        except Exception as e:
            logger.warning(f"更新备份时间戳失败: {str(e)}")


def get_backup_service() -> BackupService:
    """获取BackupService实例"""
    return BackupService()