"""
验证码生成工具
用于生成图形验证码和验证验证码
支持数字验证码和字母验证码随机切换
"""
import random
import string
import hashlib
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont
from utils.redis_cache import cache_set, cache_get, cache_delete
from utils.cache_decorator import CacheKeyBuilder


class CaptchaGenerator:
    """验证码生成器"""
    
    # 验证码长度
    CODE_LENGTH = 4
    # 验证码有效期（秒）
    CODE_EXPIRE_SECONDS = 300
    # 图片宽度
    IMAGE_WIDTH = 100
    # 图片高度
    IMAGE_HEIGHT = 40
    
    # 字母字符集（去掉容易混淆的字符）
    LETTER_CHARS = string.ascii_letters + string.digits
    LETTER_CHARS = LETTER_CHARS.replace('O', '').replace('o', '').replace('0', '').replace('l', '').replace('I', '')
    # 数字字符集
    DIGIT_CHARS = string.digits
    
    @staticmethod
    def generate_digit_code(length: int = CODE_LENGTH) -> str:
        """
        生成纯数字验证码
        
        Args:
            length: 验证码长度
        
        Returns:
            数字验证码字符串
        """
        return ''.join(random.choices(CaptchaGenerator.DIGIT_CHARS, k=length))
    
    @staticmethod
    def generate_letter_code(length: int = CODE_LENGTH) -> str:
        """
        生成字母数字验证码（字母+数字混合）
        
        Args:
            length: 验证码长度
        
        Returns:
            字母验证码字符串
        """
        return ''.join(random.choices(CaptchaGenerator.LETTER_CHARS, k=length))
    
    @staticmethod
    def generate_captcha_image(code: str) -> BytesIO:
        """
        生成验证码图片
        
        Args:
            code: 验证码字符串
        
        Returns:
            图片字节流
        """
        # 创建图片
        image = Image.new('RGB', (CaptchaGenerator.IMAGE_WIDTH, CaptchaGenerator.IMAGE_HEIGHT), color=(255, 255, 255))
        draw = ImageDraw.Draw(image)
        
        # 尝试加载字体，如果失败则使用默认字体
        try:
            font = ImageFont.truetype('arial.ttf', 28)
        except:
            font = ImageFont.load_default()
        
        # 随机颜色
        color = (random.randint(30, 100), random.randint(30, 100), random.randint(30, 100))
        
        # 绘制每个字符
        for i, char in enumerate(code):
            # 随机位置偏移
            x = 10 + i * 22 + random.randint(-3, 3)
            y = random.randint(5, 12)
            # 随机旋转角度
            angle = random.randint(-15, 15)
            
            # 创建字符图片并旋转
            char_image = Image.new('RGBA', (20, 30), (255, 255, 255, 0))
            char_draw = ImageDraw.Draw(char_image)
            char_draw.text((0, 0), char, font=font, fill=color)
            char_image = char_image.rotate(angle, expand=True)
            
            # 将字符图片粘贴到主图片
            image.paste(char_image, (x, y), char_image)
        
        # 添加干扰线
        for _ in range(3):
            start = (random.randint(0, CaptchaGenerator.IMAGE_WIDTH), random.randint(0, CaptchaGenerator.IMAGE_HEIGHT))
            end = (random.randint(0, CaptchaGenerator.IMAGE_WIDTH), random.randint(0, CaptchaGenerator.IMAGE_HEIGHT))
            draw.line([start, end], fill=(random.randint(100, 200), random.randint(100, 200), random.randint(100, 200)), width=1)
        
        # 添加干扰点
        for _ in range(20):
            px = random.randint(0, CaptchaGenerator.IMAGE_WIDTH)
            py = random.randint(0, CaptchaGenerator.IMAGE_HEIGHT)
            draw.point((px, py), fill=(random.randint(100, 200), random.randint(100, 200), random.randint(100, 200)))
        
        # 将图片转换为字节流
        buffer = BytesIO()
        image.save(buffer, format='PNG')
        buffer.seek(0)
        
        return buffer
    
    @staticmethod
    def generate() -> tuple:
        """
        生成验证码（包含图片和验证码字符串）
        只生成字母数字验证码
        
        Returns:
            (图片字节流, 验证码key)
        """
        # 只生成字母数字验证码（字母+数字混合）
        code = CaptchaGenerator.generate_letter_code()
        
        image_buffer = CaptchaGenerator.generate_captcha_image(code)
        
        # 生成唯一key用于存储
        key = hashlib.md5(f"{code}{random.random()}".encode()).hexdigest()
        cache_key = CacheKeyBuilder.captcha_key(key)
        
        # 存储验证码（5分钟过期）
        cache_set(cache_key, code.lower(), ttl=CaptchaGenerator.CODE_EXPIRE_SECONDS)
        
        return image_buffer, key
    
    @staticmethod
    def verify_captcha(key: str, code: str) -> bool:
        """
        验证验证码
        
        Args:
            key: 验证码key
            code: 用户输入的验证码
        
        Returns:
            是否验证通过
        """
        cache_key = CacheKeyBuilder.captcha_key(key)
        cached_code = cache_get(cache_key)
        
        if not cached_code:
            return False
        
        # 验证成功后删除验证码（防止重复使用）
        if cached_code == code.lower():
            cache_delete(cache_key)
            return True
        
        return False