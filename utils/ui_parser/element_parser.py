"""
UI元素解析器
从HTML、页面描述等提取UI元素信息
"""
import re
from typing import List, Dict, Optional, Any, Tuple
from dataclasses import dataclass

from core.models.ui_test import (
    UIElement,
    UIComponentType,
    ElementLocatorType,
    STANDARD_COMPONENT_MAPPINGS,
)


@dataclass
class ParsedHTML:
    """解析后的HTML元素"""
    tag: str
    attributes: Dict[str, str]
    text: Optional[str]
    xpath: str
    children: List['ParsedHTML']


class UIElementParser:
    """UI元素解析器"""
    
    # 常见的组件类型识别模式
    COMPONENT_PATTERNS = {
        UIComponentType.BUTTON: [
            r'btn[-_]?(primary|secondary|success|danger|warning|info)',
            r'button',
            r'submit',
            r'input\[type=[\'"]?(submit|button)[\'"]?\]',
        ],
        UIComponentType.INPUT: [
            r'input[type=text]',
            r'input[type=email]',
            r'input[type=password]',
            r'input[type=number]',
            r'textarea',
            r'form-control',
        ],
        UIComponentType.SELECT: [
            r'select',
            r'dropdown',
            r'form-select',
        ],
        UIComponentType.CHECKBOX: [
            r'checkbox',
            r'input[type=checkbox]',
        ],
        UIComponentType.RADIO: [
            r'radio',
            r'input[type=radio]',
        ],
        UIComponentType.LINK: [
            r'link',
            r'nav-link',
            r'<a\s+href',
        ],
        UIComponentType.TABLE: [
            r'table',
            r'data-table',
            r'grid',
        ],
        UIComponentType.MODAL: [
            r'modal',
            r'dialog',
            r'overlay',
        ],
        UIComponentType.TOAST: [
            r'toast',
            r'notification',
            r'alert[-_]?(success|danger|warning|info)',
        ],
    }
    
    def __init__(self):
        """初始化解析器"""
        self.component_mapping = {
            m.component_type: m for m in STANDARD_COMPONENT_MAPPINGS
        }
    
    def parse_html_string(self, html: str) -> List[ParsedHTML]:
        """
        解析HTML字符串
        
        Args:
            html: HTML字符串
        
        Returns:
            解析后的元素列表
        """
        elements = []
        
        # 移除注释
        html = re.sub(r'<!--.*?-->', '', html, flags=re.DOTALL)
        
        # 匹配HTML标签
        pattern = r'<(\w+)([^>]*)>([^<]*)?'
        matches = re.finditer(pattern, html)
        
        for match in matches:
            tag = match.group(1).lower()
            attr_str = match.group(2)
            text = match.group(3)
            
            # 解析属性
            attributes = self._parse_attributes(attr_str)
            
            # 生成XPath
            xpath = self._generate_xpath(tag, attributes)
            
            elements.append(ParsedHTML(
                tag=tag,
                attributes=attributes,
                text=text.strip() if text else None,
                xpath=xpath,
                children=[]
            ))
        
        return elements
    
    def _parse_attributes(self, attr_str: str) -> Dict[str, str]:
        """解析HTML属性字符串"""
        attributes = {}
        
        # 匹配 id="value" 或 id='value' 或 id=value
        id_pattern = r'id=["\']([^"\']+)["\']'
        id_match = re.search(id_pattern, attr_str)
        if id_match:
            attributes['id'] = id_match.group(1)
        
        # 匹配 class="value" 或 class='value'
        class_pattern = r'class=["\']([^"\']+)["\']'
        class_match = re.search(class_pattern, attr_str)
        if class_match:
            attributes['class'] = class_match.group(1)
        
        # 匹配 name="value" 或 name='value'
        name_pattern = r'name=["\']([^"\']+)["\']'
        name_match = re.search(name_pattern, attr_str)
        if name_match:
            attributes['name'] = name_match.group(1)
        
        # 匹配 type="value"
        type_pattern = r'type=["\']([^"\']+)["\']'
        type_match = re.search(type_pattern, attr_str)
        if type_match:
            attributes['type'] = type_match.group(1)
        
        # 匹配 placeholder="value"
        placeholder_pattern = r'placeholder=["\']([^"\']+)["\']'
        placeholder_match = re.search(placeholder_pattern, attr_str)
        if placeholder_match:
            attributes['placeholder'] = placeholder_match.group(1)
        
        # 匹配 aria-label="value"
        aria_pattern = r'aria-label=["\']([^"\']+)["\']'
        aria_match = re.search(aria_pattern, attr_str)
        if aria_match:
            attributes['aria-label'] = aria_match.group(1)
        
        # 匹配 role="value"
        role_pattern = r'role=["\']([^"\']+)["\']'
        role_match = re.search(role_pattern, attr_str)
        if role_match:
            attributes['role'] = role_match.group(1)
        
        # 匹配 data-testid="value"
        testid_pattern = r'data-testid=["\']([^"\']+)["\']'
        testid_match = re.search(testid_pattern, attr_str)
        if testid_match:
            attributes['data-testid'] = testid_match.group(1)
        
        return attributes
    
    def _generate_xpath(self, tag: str, attributes: Dict[str, str]) -> str:
        """生成XPath"""
        if 'id' in attributes:
            return f"//{tag}[@id='{attributes['id']}']"
        elif 'name' in attributes:
            return f"//{tag}[@name='{attributes['name']}']"
        elif 'class' in attributes:
            classes = attributes['class'].split()[0]
            return f"//{tag}[contains(@class,'{classes}')]"
        else:
            return f"//{tag}"
    
    def identify_component_type(self, tag: str, attributes: Dict[str, str], text: Optional[str] = None) -> UIComponentType:
        """
        识别组件类型
        
        Args:
            tag: HTML标签
            attributes: 属性字典
            text: 元素文本
        
        Returns:
            组件类型
        """
        # 如果有role属性，直接使用
        if 'role' in attributes:
            role = attributes['role'].lower()
            if 'button' in role:
                return UIComponentType.BUTTON
            elif 'link' in role or 'navigation' in role:
                return UIComponentType.LINK
            elif 'checkbox' in role:
                return UIComponentType.CHECKBOX
            elif 'radio' in role:
                return UIComponentType.RADIO
            elif 'dialog' in role or 'modal' in role:
                return UIComponentType.MODAL
            elif 'table' in role:
                return UIComponentType.TABLE
        
        # 根据标签识别
        if tag == 'button' or tag == 'input' and attributes.get('type') in ['submit', 'button']:
            return UIComponentType.BUTTON
        elif tag == 'input' and attributes.get('type') in ['text', 'email', 'password', 'number']:
            return UIComponentType.INPUT
        elif tag == 'textarea':
            return UIComponentType.INPUT
        elif tag == 'select':
            return UIComponentType.SELECT
        elif tag == 'input' and attributes.get('type') == 'checkbox':
            return UIComponentType.CHECKBOX
        elif tag == 'input' and attributes.get('type') == 'radio':
            return UIComponentType.RADIO
        elif tag == 'a':
            return UIComponentType.LINK
        elif tag == 'table':
            return UIComponentType.TABLE
        elif tag == 'form':
            return UIComponentType.FORM
        
        # 根据class识别
        if 'class' in attributes:
            class_str = attributes['class'].lower()
            for component_type, patterns in self.COMPONENT_PATTERNS.items():
                for pattern in patterns:
                    if re.search(pattern, class_str):
                        return component_type
        
        # 根据文本识别
        if text:
            text_lower = text.lower()
            if any(kw in text_lower for kw in ['登录', 'login', '注册', 'register', '提交', 'submit', '确定', 'confirm']):
                return UIComponentType.BUTTON
            elif any(kw in text_lower for kw in ['搜索', 'search', '查询']):
                return UIComponentType.INPUT
        
        return UIComponentType.OTHER
    
    def generate_locators(self, element: ParsedHTML) -> List[Dict[ElementLocatorType, str]]:
        """
        生成元素的定位器
        
        Args:
            element: 解析后的HTML元素
        
        Returns:
            定位器列表
        """
        locators = []
        
        # ID定位器
        if 'id' in element.attributes:
            locators.append({ElementLocatorType.ID: element.attributes['id']})
        
        # Name定位器
        if 'name' in element.attributes:
            locators.append({ElementLocatorType.NAME: element.attributes['name']})
        
        # CSS定位器
        if 'id' in element.attributes:
            locators.append({ElementLocatorType.CSS: f"#{element.attributes['id']}"})
        elif 'class' in element.attributes:
            class_name = element.attributes['class'].split()[0]
            locators.append({ElementLocatorType.CSS: f".{class_name}"})
        
        # XPath定位器
        locators.append({ElementLocatorType.XPATH: element.xpath})
        
        # 文本定位器（如果是链接或按钮）
        if element.tag in ['a', 'button'] and element.text:
            locators.append({ElementLocatorType.TEXT: element.text.strip()})
        
        return locators
    
    def parse_to_ui_elements(self, html: str, page_name: str = "unknown") -> List[UIElement]:
        """
        将HTML解析为UI元素列表
        
        Args:
            html: HTML字符串
            page_name: 页面名称
        
        Returns:
            UI元素列表
        """
        parsed_elements = self.parse_html_string(html)
        ui_elements = []
        
        for i, parsed in enumerate(parsed_elements):
            # 识别组件类型
            component_type = self.identify_component_type(
                parsed.tag,
                parsed.attributes,
                parsed.text
            )
            
            # 生成定位器
            locators = self.generate_locators(parsed)
            
            # 生成元素名称
            name = self._generate_element_name(parsed, i)
            
            ui_element = UIElement(
                name=name,
                component_type=component_type,
                locators=locators,
                attributes=parsed.attributes,
                description=parsed.text or "",
            )
            
            ui_elements.append(ui_element)
        
        return ui_elements
    
    def _generate_element_name(self, element: ParsedHTML, index: int) -> str:
        """生成元素名称"""
        # 优先使用aria-label
        if 'aria-label' in element.attributes:
            return element.attributes['aria-label']
        
        # 使用id
        if 'id' in element.attributes:
            name = element.attributes['id']
            # 移除常见前缀
            for prefix in ['input-', 'btn-', 'field-', 'el-']:
                if name.startswith(prefix):
                    name = name[len(prefix):]
            return name
        
        # 使用placeholder
        if 'placeholder' in element.attributes:
            return element.attributes['placeholder']
        
        # 使用文本
        if element.text:
            return element.text.strip()[:50]
        
        # 使用标签和索引
        return f"{element.tag}_{index}"
    
    def parse_page_description(self, description: str) -> Dict[str, Any]:
        """
        从页面描述中提取UI元素信息
        
        Args:
            description: 页面描述文本
        
        Returns:
            提取的元素信息字典
        """
        result = {
            "elements": [],
            "interactions": [],
            "forms": [],
        }
        
        # 提取表单信息
        form_pattern = r'表单[：:]([^\n]+)'
        form_matches = re.findall(form_pattern, description)
        result["forms"] = form_matches
        
        # 提取按钮信息
        button_pattern = r'[按钮按](?:钮)?\s*([^\n，,。]+)'
        button_matches = re.findall(button_pattern, description)
        result["interactions"].extend([{"type": "button", "name": m.strip()} for m in button_matches])
        
        # 提取输入框信息
        input_pattern = r'输入[框框]?\s*([^\n，,。]+)'
        input_matches = re.findall(input_pattern, description)
        result["interactions"].extend([{"type": "input", "name": m.strip()} for m in input_matches])
        
        # 提取链接信息
        link_pattern = r'[链接接]\s*([^\n，,。]+)'
        link_matches = re.findall(link_pattern, description)
        result["interactions"].extend([{"type": "link", "name": m.strip()} for m in link_matches])
        
        return result


def parse_ui_requirement(ui_description: str) -> Dict[str, Any]:
    """
    解析UI需求描述
    
    Args:
        ui_description: UI描述文本
    
    Returns:
        解析结果
    """
    parser = UIElementParser()
    return parser.parse_page_description(ui_description)
