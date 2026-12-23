"""Excel 读写工具 —— 负责样品台账的导入解析与导出。

表头字段对应模型字段：
Project | Stage | SKU | CFG | DUT | SN | Location | Source | Operator | Date | Remark
"""
import datetime

from django.utils import timezone

from .models import Location, Project, Sample
from django.utils.translation import gettext_lazy as _
# 表头 -> 模型字段映射（兼容大小写/空格差异）
HEADER_MAP = {
    'project': 'project',
    '项目': 'project',
    'stage': 'stage',
    '阶段': 'stage',
    'sku': 'sku',
    'cfg': 'cfg',
    '配置': 'cfg',
    'dut': 'dut',
    '被测件': 'dut',
    'sn': 'sn',
    '序列号': 'sn',
    'location': 'location',
    '位置': 'location',
    '实验室': 'location',
    '存放位置': 'location',
    'source': 'source',
    '来源': 'source',
    'operator': 'operator',
    '操作员': 'operator',
    'date': 'date',
    '日期': 'date',
    'remark': 'remark',
    '备注': 'remark',
}

# 写回 Excel 时的列顺序与表头
EXPORT_HEADERS = [
    ('project', 'Project'),
    ('stage', 'Stage'),
    ('sku', 'SKU'),
    ('cfg', 'CFG'),
    ('dut', 'DUT'),
    ('sn', 'SN'),
    ('location', 'Location'),
    ('source', 'Source'),
    ('operator', 'Operator'),
    ('date', 'Date'),
    ('remark', 'Remark'),
]

# 合法阶段集合（导入时做一次规范化校验）
VALID_STAGES = {v for v, _ in Sample.STAGE_CHOICES}


def _normalize_header(cell):
    """把单元格表头归一化为模型字段名。"""
    key = str(cell).strip()
    if key in HEADER_MAP:
        return HEADER_MAP[key]
    # 尝试匹配（表头可能带序号，如 "Project "）
    lowered = key.lower().replace(' ', '')
    for k, v in HEADER_MAP.items():
        if lowered == k.lower().replace(' ', ''):
            return v
    return None


def _normalize_date(value):
    """日期归一化：支持 datetime / date / 字符串。"""
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    if value is None or str(value).strip() == '':
        return None
    text = str(value).strip()
    for fmt in ('%Y-%m-%d', '%Y/%m/%d', '%Y.%m.%d', '%Y%m%d'):
        try:
            return datetime.datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    # 兜底：Excel 序列号
    try:
        return datetime.datetime(1899, 12, 30).date() + datetime.timedelta(days=int(float(text)))
    except (ValueError, TypeError):
        return None


def parse_workbook(workbook):
    """解析一个 openpyxl 工作簿，返回模型字段值的行列表。

    每行 dict 的键为模型字段名，值为原始（未关联外键的）值。
    跳过全空行，第一行作为表头。
    """
    ws = workbook.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return []

    # 表头归一化
    header_map = {}
    for idx, cell in enumerate(rows[0]):
        field = _normalize_header(cell)
        if field is not None:
            header_map[idx] = field

    parsed = []
    for raw in rows[1:]:
        if all(v is None or str(v).strip() == '' for v in raw):
            continue
        record = {}
        for idx, field in header_map.items():
            value = raw[idx] if idx < len(raw) else None
            if field == 'date':
                value = _normalize_date(value)
            elif field == 'remark':
                value = '' if value is None else str(value)
            elif isinstance(value, (int, float)):
                # SN/SKU 等转字符串，避免 111122 -> '111122.0'
                value = str(int(value)) if float(value).is_integer() else str(value)
            else:
                value = '' if value is None else str(value).strip()
            record[field] = value
        parsed.append(record)
    return parsed


def get_or_create_project(name):
    """按项目名获取或创建项目，返回 Project 实例。"""
    name = (name or '').strip()
    if not name:
        name = _('未命名项目')
    project, _ = Project.objects.get_or_create(name=name)
    return project


def import_records(records, upsert=True):
    """将解析后的记录写入数据库。

    以 SN 为主键：upsert=True 时已存在则更新，否则新建。
    返回统计信息 dict。
    """
    stats = {'created': 0, 'updated': 0, 'skipped': 0, 'errors': 0}
    for rec in records:
        sn = rec.get('sn', '')
        if not sn:
            stats['errors'] += 1
            continue
        stage = rec.get('stage') or ''
        if stage not in VALID_STAGES:
            stage = Sample.STAGE_OTHER
        project = Project.objects.filter(name=(rec.get('project') or '').strip()).first()
        location = (rec.get('location') or '').strip()
        if project is None or (location and not Location.objects.filter(name=location).exists()):
            stats['errors'] += 1
            continue

        defaults = {
            'project': project,
            'stage': stage,
            'sku': rec.get('sku', ''),
            'cfg': rec.get('cfg', ''),
            'dut': rec.get('dut', ''),
            'location': location,
            'source': rec.get('source', ''),
            'operator': rec.get('operator', ''),
            'date': rec.get('date') or timezone.localdate(),
            'remark': rec.get('remark', ''),
        }

        existing = Sample.objects.filter(sn=sn).first()
        if existing:
            if upsert:
                for field, value in defaults.items():
                    setattr(existing, field, value)
                existing.save()
                stats['updated'] += 1
            else:
                stats['skipped'] += 1
        else:
            Sample.objects.create(sn=sn, **defaults)
            stats['created'] += 1
    return stats


def export_rows():
    """导出所有样品为行列表，第一行为表头。"""
    rows = [[label for _, label in EXPORT_HEADERS]]
    for sample in Sample.objects.select_related('project').all():
        rows.append([
            sample.project.name,
            sample.stage,
            sample.sku,
            sample.cfg,
            sample.dut,
            sample.sn,
            sample.location,
            sample.source,
            sample.operator,
            sample.date.strftime('%Y-%m-%d') if sample.date else '',
            sample.remark,
        ])
    return rows
