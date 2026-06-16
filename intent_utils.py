# intent_utils.py
import re
from typing import Dict, Tuple


def extract_legal_elements(question: str) -> Dict[str, str]:
    elements = {
        "behavior": "",
        "object": "",
        "damage": "",
        "demand": ""
    }
    # 扩展行为关键词（覆盖所有测试用例）
    behavior_keywords = [
        "扔", "倒", "堆", "欠", "拖", "打", "骂", "占", "堵", "拖欠", "拒绝", "损坏",
        "家暴", "殴打", "虐待", "遗弃", "暴力", "伤害", "泄露", "盗用", "逾期", "迟到",
        "辞退", "开除", "拒赔", "不修", "扰民", "噪音", "吵", "侵权", "复制", "冒名",
        "翻新", "漏水", "不还", "拖延"
    ]
    object_keywords = [
        "垃圾", "工资", "钱", "押金", "租金", "噪音", "漏水", "车位", "门口", "房屋",
        "人身", "健康", "身体", "财产", "精神", "名誉", "信息", "身份证", "专利", "图片",
        "合同", "货款", "手机", "翻新机", "地板", "借条", "医疗费", "保险", "交强险",
        "员工", "公司", "供应商", "婚姻", "离婚", "借贷", "劳动仲裁"
    ]
    damage_keywords = [
        "异味", "臭味", "损坏", "受伤", "损失", "影响", "不便", "污染", "残疾", "死亡",
        "抑郁", "恐慌", "精神损害", "霉菌", "漏水", "贬值", "停产", "冒名贷款"
    ]
    demand_keywords = [
        "赔偿", "停止", "道歉", "清理", "归还", "解决", "投诉", "起诉", "恢复", "整改",
        "损害赔偿", "离婚损害赔偿", "精神损害抚慰金", "补偿", "违约金", "加付赔偿金",
        "三倍赔偿", "退货", "维修", "扣除租金", "仲裁", "报警", "维权", "合规",
        "经济补偿", "支付工资"
    ]

    # 匹配
    for kw in behavior_keywords:
        if kw in question:
            elements["behavior"] = kw
            break
    for kw in object_keywords:
        if kw in question:
            elements["object"] = kw
            break
    for kw in damage_keywords:
        if kw in question:
            elements["damage"] = kw
            break
    for kw in demand_keywords:
        if kw in question:
            elements["demand"] = kw
            break

    # 特殊场景补充（当关键词未匹配时）
    if not elements["behavior"]:
        if "家暴" in question:
            elements["behavior"] = "家庭暴力"
        elif "泄露" in question:
            elements["behavior"] = "信息泄露"
        elif "盗用" in question:
            elements["behavior"] = "盗用"
        elif "逾期交货" in question:
            elements["behavior"] = "逾期交货"
        elif "辞退" in question:
            elements["behavior"] = "辞退"
        elif "噪音" in question:
            elements["behavior"] = "制造噪音"
        elif "翻新" in question:
            elements["behavior"] = "售卖翻新机"
        elif "漏水" in question:
            elements["behavior"] = "未维修漏水"
    if not elements["object"]:
        if "离婚" in question:
            elements["object"] = "婚姻关系"
        elif "工资" in question:
            elements["object"] = "劳动报酬"
        elif "手机" in question:
            elements["object"] = "商品"
        elif "借条" in question:
            elements["object"] = "借贷关系"
        elif "交强险" in question:
            elements["object"] = "交通事故赔偿"
        elif "专利" in question:
            elements["object"] = "外观设计专利"
        elif "身份证" in question:
            elements["object"] = "个人信息"
        elif "合同" in question and "逾期" in question:
            elements["object"] = "购销合同"
    if not elements["demand"]:
        if "损害赔偿" in question or "赔偿" in question:
            elements["demand"] = "损害赔偿"
        elif "仲裁" in question:
            elements["demand"] = "劳动仲裁"
        elif "退货" in question:
            elements["demand"] = "退货退款"
        elif "合规" in question:
            elements["demand"] = "合规操作指导"
    return elements


def is_info_sufficient_for_legal(question: str, elements: Dict[str, str]) -> Tuple[bool, str]:
    # 快速通过：问题长度超过30字且包含典型法律场景关键词
    long_enough = len(question.strip()) > 30
    typical_keywords = [
        "家暴", "离婚", "拖欠工资", "翻新机", "漏水", "借条", "交强险", "噪音", "逾期交货",
        "盗用", "专利", "违纪", "泄露", "身份证", "冒名贷款", "辞退", "合同", "劳动仲裁"
    ]
    has_typical = any(kw in question for kw in typical_keywords)
    if long_enough and has_typical:
        return True, ""

    # 分领域判断，提高准确性
    # 婚姻家庭
    if "家暴" in question or "离婚" in question:
        if not elements["behavior"] or elements["behavior"] == "":
            return False, "请补充具体侵害行为（如家暴、殴打、虐待等）。"
        if not elements["demand"]:
            return False, "请补充您的诉求（如离婚、损害赔偿、精神抚慰金等）。"
        return True, ""

    # 劳动争议
    if any(k in question for k in ["工资", "劳动仲裁", "辞退", "经济补偿"]):
        if not elements["behavior"]:
            return False, "请补充具体争议行为（如拖欠工资、违法辞退等）。"
        if not elements["object"]:
            return False, "请补充涉及对象（如工资、劳动合同等）。"
        if not elements["demand"]:
            return False, "请补充您的诉求（如支付工资、经济补偿、仲裁等）。"
        return True, ""

    # 消费维权
    if any(k in question for k in ["翻新机", "退货", "消费者权益", "三倍赔偿"]):
        if not elements["object"]:
            return False, "请补充商品或服务描述。"
        if not elements["demand"]:
            return False, "请补充您的诉求（如退货、三倍赔偿等）。"
        return True, ""

    # 房屋租赁
    if any(k in question for k in ["漏水", "房东", "租金", "维修"]):
        if not elements["behavior"]:
            return False, "请补充房东的具体行为（如不维修、拒退押金等）。"
        if not elements["demand"]:
            return False, "请补充您的诉求（如维修、扣减租金等）。"
        return True, ""

    # 民间借贷
    if any(k in question for k in ["借条", "借钱", "不还"]):
        if not elements["behavior"]:
            return False, "请补充对方的违约行为（如逾期不还等）。"
        if not elements["object"]:
            return False, "请补充借款金额、是否有借条。"
        if not elements["demand"]:
            return False, "请补充您的诉求（如起诉、支付利息等）。"
        return True, ""

    # 交通事故
    if any(k in question for k in ["车祸", "交强险", "全责"]):
        if not elements["object"]:
            return False, "请补充事故责任认定情况。"
        if not elements["demand"]:
            return False, "请补充您的诉求（如医疗费赔偿等）。"
        return True, ""

    # 邻里/物业
    if any(k in question for k in ["邻居", "物业", "噪音"]):
        if not elements["behavior"]:
            return False, "请补充具体扰民行为（如噪音、堆放垃圾等）。"
        if not elements["demand"]:
            return False, "请补充您的诉求（如制止、赔偿等）。"
        return True, ""

    # 中小企业商事
    if "合同" in question and ("逾期交货" in question or "违约金" in question):
        if not elements["behavior"]:
            return False, "请补充对方的违约行为（如逾期交货、质量不符等）。"
        if not elements["demand"]:
            return False, "请补充您的诉求（如违约金、赔偿损失等）。"
        return True, ""

    # 知识产权
    if any(k in question for k in ["专利", "盗用", "图片"]):
        if not elements["behavior"]:
            return False, "请补充侵权行为（如盗用图片、仿冒专利等）。"
        if not elements["demand"]:
            return False, "请补充您的诉求（如停止侵权、赔偿等）。"
        return True, ""

    # 用工合规
    if "辞退" in question and "合规" in question:
        if not elements["behavior"]:
            return False, "请补充员工的违纪行为。"
        if not elements["demand"]:
            return False, "请补充希望达到的合规目标（如降低仲裁风险）。"
        return True, ""

    # 网络侵权与个人信息保护
    if any(k in question for k in ["泄露", "身份证", "冒名贷款"]):
        if not elements["behavior"]:
            return False, "请补充具体侵权行为（如泄露个人信息、冒名贷款等）。"
        if not elements["demand"]:
            return False, "请补充您的诉求（如赔偿、追究网站责任等）。"
        return True, ""

    # 通用原逻辑（兜底）
    missing = []
    if not elements["behavior"]:
        missing.append("具体行为（例如：扔垃圾、拖欠工资、打人等）")
    if not elements["object"]:
        missing.append("涉及对象（例如：垃圾、工资、房屋等）")
    if not elements["demand"]:
        missing.append("您的诉求（例如：要求赔偿、停止侵害、道歉等）")
    if len(question.strip()) < 10:
        missing.append("更详细的问题描述")

    if missing:
        return False, f"请补充以下信息：{', '.join(missing)}。"
    return True, ""