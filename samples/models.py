"""数据模型 —— 字段对应 Excel 台账列 + 系统管理字段。

Excel 列: Project | Stage | SKU | CFG | DUT | SN | Location | Source | Operator | Date | Remark
精确查询: Project, Stage, SKU, SN, Location, Operator, Date
模糊查询: CFG, DUT, Source, Remark
"""
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _

class User(AbstractUser):
    """自定义用户：区分 管理员 / 个人"""

    ROLE_ADMIN = 'admin'   # 管理员：可管理用户 + 全部样品功能
    ROLE_USER = 'user'     # 个人：仅样品操作与管理
    ROLE_CHOICES = [
        (ROLE_ADMIN, _('管理员')),
        (ROLE_USER, _('个人')),
    ]

    role = models.CharField(_('角色'), max_length=10, choices=ROLE_CHOICES,
                            default=ROLE_USER)
    # 个人账号显示名
    display_name = models.CharField(_('姓名'), max_length=50, blank=True, default='')

    class Meta(AbstractUser.Meta):
        verbose_name = _('系统用户')
        verbose_name_plural = _('系统用户')

    def __str__(self):
        return '{}（{}）'.format(self.username,
                               dict(self.ROLE_CHOICES).get(self.role, self.role))

    def is_admin(self):
        return self.role == self.ROLE_ADMIN


class Project(models.Model):
    """项目（对应 Excel Project 列，精确查询）"""
    name = models.CharField(_('项目名称'), max_length=100, unique=True)
    description = models.CharField(_('项目描述'), max_length=255, blank=True, default='')
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)

    class Meta:
        ordering = ['name']
        verbose_name = _('项目')
        verbose_name_plural = _('项目')

    def __str__(self):
        return self.name


class Location(models.Model):
    """管理员维护的 Location 字典，样品仍保存位置名称以兼容历史数据。"""
    name = models.CharField(_('Location 名称'), max_length=100, unique=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Location'
        verbose_name_plural = 'Locations'

    def __str__(self):
        return self.name


class Sample(models.Model):
    """实验室样品（对应 Excel 一行记录）"""

    STAGE_CHOICES = [
        ('DVT', 'DVT（设计验证）'),
        ('EVT', 'EVT（工程验证）'),
        ('ORT', 'ORT（可靠性验证）'),
        ('ORT1', 'ORT1'),
        ('ORT6', 'ORT6'),
        ('PR', 'PR（预量产）'),
        ('MP', 'MP（量产）'),
        ('OTHER', '其他'),
    ]

    # 库存状态
    STATUS_IN = 'in_stock'    # 在库
    STATUS_OUT = 'out_stock'  # 出库
    STATUS_CHOICES = [
        (STATUS_IN, _('在库')),
        (STATUS_OUT, _('出库')),
    ]

    # ---------- 业务字段 ----------
    project = models.ForeignKey(
        Project, verbose_name='Project', on_delete=models.PROTECT,
        related_name='samples',
    )
    stage = models.CharField('Stage', max_length=20, choices=STAGE_CHOICES,
                             default='DVT')
    sku = models.CharField('SKU', max_length=50, blank=True, default='')
    cfg = models.CharField('CFG（配置）', max_length=50, blank=True, default='')
    dut = models.CharField('DUT（被测件）', max_length=100, blank=True, default='')
    sn = models.CharField('SN（序列号）', max_length=100, unique=True)
    location = models.CharField('Location', max_length=100,
                                blank=True, default='')
    source = models.CharField('Source', max_length=100, blank=True, default='')
    operator = models.CharField('Operator', max_length=50, blank=True, default='')
    date = models.DateField('Date', blank=True, null=True)
    remark = models.TextField('Instructions', blank=True, default='')

    # ---------- 系统字段 ----------
    status = models.CharField(_('库存状态'), max_length=10,
                              choices=STATUS_CHOICES, default=STATUS_IN)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        ordering = ['-date', '-id']
        verbose_name = _('样品')
        verbose_name_plural = _('样品')

    def __str__(self):
        return '{}-{}'.format(self.project.name, self.sn)

    def status_label(self):
        return dict(self.STATUS_CHOICES).get(self.status, self.status)

    def stage_label(self):
        return dict(self.STAGE_CHOICES).get(self.stage, self.stage)


class StockLog(models.Model):
    """出入库登记流水。"""

    TYPE_IN = 'in'      # 入库
    TYPE_OUT = 'out'    # 出库
    TYPE_DELETE = 'delete' #删除
    TYPE_CHOICES = [
        (TYPE_IN, _('入库')),
        (TYPE_OUT, _('出库')),
        (TYPE_DELETE, _('删除')),
    ]

    sample = models.ForeignKey(
        Sample, verbose_name=_('样品'), on_delete=models.SET_NULL,
        null=True, blank=True,related_name='stock_logs',
    )
    sample_sn = models.CharField(_('SN快照'), max_length=100,blank=True,default='')
    type = models.CharField(_('类型'), max_length=10, choices=TYPE_CHOICES)
    operator = models.ForeignKey(
        User, verbose_name=_('操作人'), on_delete=models.SET_NULL,
        null=True, blank=True, related_name='stock_logs',
    )
    operator_name = models.CharField(_('操作人姓名'), max_length=50, blank=True, default='')
    from_location = models.CharField(_('原位置'), max_length=100, blank=True, default='')
    to_location = models.CharField(_('目标位置'), max_length=100, blank=True, default='')
    remark = models.CharField(_('操作说明'), max_length=255, blank=True, default='')
    created_at = models.DateTimeField(_('操作时间'), auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = _('出入库记录')
        verbose_name_plural = _('出入库记录')

    @property
    def sn_display(self):
        if self.sample:
            return self.sample.sn
        return self.sample_sn or '-'

    def __str__(self):
        return '{} {} {}'.format(
            self.sn_display,
            dict(self.TYPE_CHOICES).get(self.type, self.type),
            self.created_at.strftime('%Y-%m-%d %H:%M'))
