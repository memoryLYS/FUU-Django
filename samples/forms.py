from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.password_validation import validate_password

from .models import Project, Sample, User

# ============ 登录 ============
class LoginForm(forms.Form):
    username = forms.CharField(
        label='账号', max_length=150,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '请输入账号',
                                      'autofocus': True}),
    )
    password = forms.CharField(
        label='密码', max_length=128,
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': '请输入密码'}),
    )
    role = forms.ChoiceField(
        label='登录身份', choices=User.ROLE_CHOICES, initial=User.ROLE_USER,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

    def clean(self):
        cleaned = super().clean()
        username = cleaned.get('username')
        password = cleaned.get('password')
        role = cleaned.get('role')
        user = authenticate(username=username, password=password)
        if user is None:
            raise forms.ValidationError('账号或密码错误。')
        if user.role != role:
            raise forms.ValidationError(
                '登录身份与账号角色不匹配（请选择「{}」）。'.format(
                    dict(User.ROLE_CHOICES).get(user.role, user.role)))
        cleaned['user'] = user
        return cleaned


# ============ 用户管理（管理员） ============
class UserForm(forms.ModelForm):
    """新增 / 编辑个人账号（管理员操作）。"""
    password = forms.CharField(
        label='密码', required=False, max_length=128,
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': '留空则不修改密码'}),
        help_text='新增时必填；编辑时留空表示保持原密码。',
    )

    class Meta:
        model = User
        fields = ['username', 'display_name', 'role', 'is_active']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
            'display_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '如：张三'}),
            'role': forms.Select(attrs={'class': 'form-select'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def clean_username(self):
        username = self.cleaned_data.get('username')
        qs = User.objects.filter(username=username)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError('该账号已存在。')
        return username

    def clean_password(self):
        password = self.cleaned_data.get('password')
        if password:
            # 校验密码强度；用户对象尚未完全构造，仅用 username 做临时对象
            try:
                validate_password(password, User(username=self.cleaned_data.get('username', '')))
            except forms.ValidationError as exc:
                self.add_error('password', exc)
        return password

    def clean(self):
        cleaned = super().clean()
        if not self.instance.pk and not cleaned.get('password'):
            self.add_error('password', '新增账号时必须填写密码。')
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        password = self.cleaned_data.get('password')
        if password:
            user.set_password(password)
        if commit:
            user.save()
        return user


# ============ 项目 ============
class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ['name', 'description']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '如：A项目'}),
            'description': forms.TextInput(attrs={'class': 'form-control'}),
        }


# ============ 样品新增/编辑 ============
class SampleForm(forms.ModelForm):
    date = forms.DateField(
        label='日期', required=False,
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        help_text='留空则默认当天',
    )

    class Meta:
        model = Sample
        fields = ['project', 'stage', 'sku', 'cfg', 'dut', 'sn',
                  'location', 'source', 'operator', 'date', 'remark', 'status']
        widgets = {
            'project': forms.Select(attrs={'class': 'form-control'}),
            'stage': forms.Select(attrs={'class': 'form-control'}),
            'sku': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '如：ABC'}),
            'cfg': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '如：G2'}),
            'dut': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '如：A-1'}),
            'sn': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '样品序列号（唯一）'}),
            'location': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '如：实验室-1'}),
            'source': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '如：北京'}),
            'operator': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '操作员姓名'}),
            'remark': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'status': forms.Select(attrs={'class': 'form-select'}),
        }

    def clean_date(self):
        date = self.cleaned_data.get('date')
        if not date:
            from django.utils import timezone
            date = timezone.localdate()
        return date

    def clean_sn(self):
        sn = self.cleaned_data.get('sn')
        if sn:
            sn = sn.strip()
        if not sn:
            raise forms.ValidationError('SN（序列号）不能为空')
        return sn


# ============ 查询：带色列精确 + 无色列模糊 ============
class SampleQueryForm(forms.Form):
    # 带填充色列 —— 精确匹配
    project = forms.ModelChoiceField(
        label='项目（精确）', required=False, queryset=Project.objects.none(),
        widget=forms.Select(attrs={'class': 'form-select form-select-sm'}),
    )
    stage = forms.ChoiceField(
        label='阶段（精确）', required=False, choices=[('', '全部')] + Sample.STAGE_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select form-select-sm'}),
    )
    sku = forms.CharField(label='SKU（精确）', required=False,
                          widget=forms.TextInput(attrs={'class': 'form-control form-control-sm'}))
    sn = forms.CharField(label='SN（精确）', required=False,
                         widget=forms.TextInput(attrs={'class': 'form-control form-control-sm'}))
    location = forms.CharField(label='Location（精确）', required=False,
                               widget=forms.TextInput(attrs={'class': 'form-control form-control-sm'}))
    operator = forms.CharField(label='Operator（精确）', required=False,
                               widget=forms.TextInput(attrs={'class': 'form-control form-control-sm'}))
    date = forms.DateField(label='Date（精确）', required=False,
                           widget=forms.DateInput(attrs={'class': 'form-control form-control-sm', 'type': 'date'}))
    # 无填充色列 —— 模糊匹配
    cfg = forms.CharField(label='CFG（模糊）', required=False,
                          widget=forms.TextInput(attrs={'class': 'form-control form-control-sm'}))
    dut = forms.CharField(label='DUT（模糊）', required=False,
                          widget=forms.TextInput(attrs={'class': 'form-control form-control-sm'}))
    source = forms.CharField(label='Source（模糊）', required=False,
                             widget=forms.TextInput(attrs={'class': 'form-control form-control-sm'}))
    remark = forms.CharField(label='Remark（模糊）', required=False,
                             widget=forms.TextInput(attrs={'class': 'form-control form-control-sm'}))
    status = forms.ChoiceField(
        label='库存状态', required=False, choices=[('', '全部')] + Sample.STATUS_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select form-select-sm'}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['project'].queryset = Project.objects.all().order_by('name')


# ============ 入库 / 出库 ============
class StockInForm(forms.Form):
    """入库登记：按 SN 入库（样品必须已存在，否则先新增样品）。"""
    sn = forms.CharField(
        label='扫描 / 输入 SN', max_length=100,
        widget=forms.TextInput(attrs={
            'class': 'form-control form-control-lg',
            'placeholder': '扫描 SN 后按回车，或手动输入',
            'autofocus': True, 'autocomplete': 'off',
        }),
    )
    location = forms.CharField(
        label='入库位置', required=False, max_length=100,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '留空则沿用样品现有位置'}),
    )


class StockOutForm(forms.Form):
    """出库登记：按 SN 查询，修改 Location 后出库。"""
    sn = forms.CharField(
        label='扫描 / 输入 SN', max_length=100,
        widget=forms.TextInput(attrs={
            'class': 'form-control form-control-lg',
            'placeholder': '扫描 SN 后按回车，弹出样品信息',
            'autofocus': True, 'autocomplete': 'off',
        }),
    )


class ExcelImportForm(forms.Form):
    """Excel 导入表单"""
    file = forms.FileField(
        label='选择 Excel 文件 (.xlsx)',
        widget=forms.ClearableFileInput(attrs={'class': 'form-control', 'accept': '.xlsx'}),
    )
    upsert = forms.BooleanField(
        label='已存在的 SN 自动更新（upsert）', required=False, initial=True,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
    )
