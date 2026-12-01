"""领域模型与场景要素表。

19 项场景要素的维度划分依据 SRS 4.2.1.2「场景要素抽取与结构化建模」：
无人机属性 / 运行方式 / 空间与环境 / 信息与交通关系 / 人员与程序，
每个字段记录取值、单位、来源及确认状态，并区分资料事实、规范要求、
研究选择、推导结果与待确认假设（SRS 4.2.1.2 第 2、3 条）。

注意：SRS 未逐条列举这 19 项，此处按其维度定义归纳，属推导结果，
需业务方确认后方可视为完备性守卫的正式口径。
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

EvidenceLevel = Literal["A", "B", "C", "D"]
LEVEL_ORDER: dict[str, int] = {"A": 4, "B": 3, "C": 2, "D": 1}
LEVEL_LABEL: dict[str, str] = {
    "A": "直接条款依据",
    "B": "间接/组合依据",
    "C": "类比或原则性依据",
    "D": "无依据（不得入库）",
}

ElementSource = Literal["user", "document", "clause", "inferred", "assumption"]


class ScenarioField(BaseModel):
    key: str
    label: str
    group: str
    required: bool = True
    hint: str = ""


SCENARIO_FIELDS: list[ScenarioField] = [
    # 无人机属性
    ScenarioField(key="aircraft_class", label="机型类别", group="无人机属性",
                  hint="多旋翼 / 固定翼 / 复合翼 / 无人自转旋翼机"),
    ScenarioField(key="mtow_kg", label="最大起飞重量(kg)", group="无人机属性",
                  hint="用于判定适用规章分类（微型/轻型/小型/中型/大型）"),
    ScenarioField(key="capability", label="机载能力", group="无人机属性",
                  hint="感知避让、降落伞、链路冗余、地理围栏等"),
    # 运行方式
    ScenarioField(key="mission", label="任务类型", group="运行方式",
                  hint="巡检 / 物流 / 应急投送 / 测绘 / 载人"),
    ScenarioField(key="visual_range", label="视距条件", group="运行方式",
                  hint="视距内（VLOS）/ 超视距（BVLOS）"),
    ScenarioField(key="max_altitude_m", label="高度上限(m)", group="运行方式",
                  hint="相对起降点或相对地面的最大运行高度"),
    ScenarioField(key="route_geom", label="航路几何", group="运行方式",
                  hint="起终点、航段、转弯半径、最小水平间隔"),
    ScenarioField(key="schedule", label="运行时段", group="运行方式",
                  hint="昼间 / 夜间 / 全天；是否跨民航空域时段"),
    # 空间与环境
    ScenarioField(key="airspace_class", label="空域类型", group="空间与环境",
                  hint="管制空域 / 非管制空域 / 隔离空域 / 融合空域"),
    ScenarioField(key="overflight_area", label="飞越区域性质", group="空间与环境",
                  hint="人口密集区 / 一般城区 / 空旷地带 / 水域"),
    ScenarioField(key="takeoff_site", label="起降场地", group="空间与环境",
                  hint="场地性质、与人员/建筑的间距、是否公众可达"),
    ScenarioField(key="weather_min", label="气象最低条件", group="空间与环境",
                  hint="能见度、云底高、风速上限、降水与结冰限制"),
    ScenarioField(key="obstacle_density", label="障碍物密度", group="空间与环境",
                  hint="建筑、线缆、塔吊等分布的稠密程度"),
    # 信息与交通关系
    ScenarioField(key="comm_link", label="通信链路", group="信息与交通关系",
                  hint="链路类型、备份链路、失效判定时间"),
    ScenarioField(key="surveillance", label="监视与导航", group="信息与交通关系",
                  hint="GNSS、ADS-B、雷达、视觉定位等"),
    ScenarioField(key="traffic_relation", label="交通关系", group="信息与交通关系",
                  hint="同向 / 交叉 / 汇入 / 对向"),
    # 人员与程序
    ScenarioField(key="operator_qual", label="操作员资质", group="人员与程序",
                  hint="执照类别、机型等级、经历小时"),
    ScenarioField(key="observer", label="观察员配置", group="人员与程序",
                  hint="是否配置、位置、通信方式"),
    ScenarioField(key="emergency_procedure", label="应急与报备", group="人员与程序",
                  hint="失控处置、迫降区选择、报备与通报对象"),
]

FIELD_BY_KEY: dict[str, ScenarioField] = {f.key: f for f in SCENARIO_FIELDS}
TOTAL_FIELDS = len(SCENARIO_FIELDS)


class ElementValue(BaseModel):
    key: str
    value: str | None = None
    unit: str | None = None
    source: ElementSource = "user"
    confirmed: bool = False
    evidence_ids: list[str] = Field(default_factory=list)
    question_id: str | None = None


class Question(BaseModel):
    qid: str
    key: str
    text: str
    options: list[str] = Field(default_factory=list)
    recommended: str | None = None
    reason: str = ""
    status: Literal["open", "answered", "adjudicated", "expired"] = "open"
    answer: str | None = None
    asked_at: str = ""


class Clause(BaseModel):
    cid: str
    source: str
    article_no: str
    title: str
    text: str
    tags: list[str] = Field(default_factory=list)
    effective_from: str | None = None
    note: str = ""


class Evidence(BaseModel):
    eid: str
    clause_id: str
    quote: str
    level: EvidenceLevel
    score: float = 0.0
    reason: str = ""


class RuleEntry(BaseModel):
    rid: str
    title: str
    statement: str
    condition: str = ""
    action: str = ""
    params: dict[str, str] = Field(default_factory=dict)
    evidence_ids: list[str] = Field(default_factory=list)
    level: EvidenceLevel = "D"
    status: Literal["draft", "checked", "rejected", "final"] = "draft"
    revision: int = 1


class CheckFinding(BaseModel):
    fid: str
    kind: Literal["conflict", "range", "unit", "reachability", "coverage"]
    severity: Literal["block", "warn", "info"]
    entry_ids: list[str] = Field(default_factory=list)
    clause_ids: list[str] = Field(default_factory=list)
    message: str
    suggests: str = ""


def weakest_level(levels: list[str]) -> EvidenceLevel:
    """一组证据中最低的等级，决定条目整体可信度。"""
    if not levels:
        return "D"
    return min(levels, key=lambda x: LEVEL_ORDER.get(x, 0))  # type: ignore[return-value]
