"""样品管理视图：登录/权限、看板、查询列表、增删改、出入库、用户管理、Excel 导入导出。"""
import datetime
import functools

from django.contrib import messages
from django.contrib.auth import login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import HttpResponse, QueryDict
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.utils.translation import gettext_lazy as _
from .forms import (ExcelImportForm, LoginForm, ProjectForm, SampleForm,
                    SampleQueryForm, StockInForm, StockOutForm, UserForm, LocationForm)
from .models import Location, Project, Sample, StockLog, User


# ============ 权限装饰器 ============
def admin_required(view_func):
    """仅管理员可访问。"""
    @functools.wraps(view_func)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not request.user.is_admin():
            messages.error(request, _('该功能仅管理员可用。'))
            return redirect('samples:dashboard')
        return view_func(request, *args, **kwargs)
    return wrapper


# ============ 登录 / 登出 ============
def login_view(request):
    if request.user.is_authenticated:
        return redirect('samples:dashboard')
    form = LoginForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.cleaned_data['user']
        auth_login(request, user)
        messages.success(request, 'Welocome，{}。'.format(user.get_username()))
        return redirect('samples:dashboard')
    return render(request, 'samples/login.html', {'form': form})


@require_POST
def logout_view(request):
    auth_logout(request)
    return redirect('samples:login')


# ============ 看板 ============
@login_required
def dashboard(request):
    stage_counts = (Sample.objects.values('stage')
                    .annotate(count=Count('id')).order_by('-count'))
    stage_labels = dict(Sample.STAGE_CHOICES)
    for item in stage_counts:
        item['label'] = stage_labels.get(item['stage'], item['stage'])

    project_counts = (Sample.objects.values('project__name')
                      .annotate(count=Count('id')).order_by('-count'))
    location_counts = (Sample.objects.values('location')
                       .annotate(count=Count('id')).order_by('-count'))
    recent = Sample.objects.select_related('project').all()[:10]

    context = {
        'total': Sample.objects.count(),
        'in_count': Sample.objects.filter(status=Sample.STATUS_IN).count(),
        'out_count': Sample.objects.filter(status=Sample.STATUS_OUT).count(),
        'project_count': Project.objects.count(),
        'stage_counts': list(stage_counts),
        'project_counts': list(project_counts),
        'location_counts': list(location_counts),
        'recent': recent,
    }
    return render(request, 'samples/dashboard.html', context)


# ============ 查询列表（精确 + 模糊） ============
@login_required
def sample_list(request):
    qs = Sample.objects.select_related('project').all()

    form = SampleQueryForm(request.GET)
    if form.is_valid():
        data = form.cleaned_data
        # —— 精确匹配 ——
        if data.get('project'):
            qs = qs.filter(project=data['project'])
        if data.get('stage'):
            qs = qs.filter(stage=data['stage'])
        if data.get('sku'):
            qs = qs.filter(sku=data['sku'].strip())
        if data.get('sn'):
            qs = qs.filter(sn=data['sn'].strip())
        if data.get('location'):
            qs = qs.filter(location=data['location'].strip())
        if data.get('operator'):
            qs = qs.filter(operator=data['operator'].strip())
        if data.get('date'):
            qs = qs.filter(date=data['date'])
        # —— 模糊匹配 ——
        if data.get('cfg'):
            qs = qs.filter(cfg__icontains=data['cfg'].strip())
        if data.get('dut'):
            qs = qs.filter(dut__icontains=data['dut'].strip())
        if data.get('source'):
            qs = qs.filter(source__icontains=data['source'].strip())
        if data.get('remark'):
            qs = qs.filter(remark__icontains=data['remark'].strip())
        if data.get('status'):
            qs = qs.filter(status=data['status'])

    allowed_sizes = (10, 20, 50, 100, 200)
    try:
        page_size = int(request.GET.get('page_size', 20))
    except (ValueError, TypeError):
        page_size = 20
    if page_size not in allowed_sizes:
        page_size = 20
    paginator = Paginator(qs, page_size)
    page = paginator.get_page(request.GET.get('page'))
    query_params = request.GET.copy()
    query_params.pop('page', None)
    preserved_query = query_params.urlencode()

    context = {
        'page_obj': page,
        'form': form,
        'total_count': paginator.count,
        'page_size': page_size,
        'page_sizes': allowed_sizes,
        'preserved_query': preserved_query,
    }
    return render(request, 'samples/sample_list.html', context)


# ============ 样品增删改 ============
@login_required
def sample_create(request):
    if request.method == 'POST':
        form = SampleForm(request.POST)
        if form.is_valid():
            sample = form.save()
            StockLog.objects.create(
                sample=sample,
                sample_sn=sample.sn,
                type=StockLog.TYPE_IN,
                operator=request.user,
                operator_name=request.user.display_name or request.user.username,
                to_location=sample.location, remark=_('新增样品并入库'),
            )
            messages.success(request, _('样品已新增并入库存档。'))
            return redirect('samples:sample_list')
    else:
        form = SampleForm()
    return render(request, 'samples/sample_form.html', {'form': form, 'title': _('新增样品')})


@login_required
def sample_update(request, pk):
    sample = get_object_or_404(Sample, pk=pk)
    if request.method == 'POST':
        form = SampleForm(request.POST, instance=sample)
        if form.is_valid():
            form.save()
            messages.success(request, _('样品已更新。'))
            return redirect('samples:sample_list')
    else:
        form = SampleForm(instance=sample)
    return render(request, 'samples/sample_form.html',
                  {'form': form, 'title': _('编辑样品'), 'sample': sample})


@login_required
@require_POST
def sample_delete(request, pk):
    sample = get_object_or_404(Sample, pk=pk)
    sn = sample.sn
    StockLog.objects.create(
        sample=sample,
        sample_sn=sn,
        type=StockLog.TYPE_DELETE,
        operator=request.user,
        operator_name=request.user.display_name or request.user.username,
        from_location=sample.location,
        to_location='',
        remark=str(_('删除样品（原状态：{}').format(sample.stage_label())),
    )
    sample.delete()
    messages.success(request, _('样品「{}」已删除。').format(sn))
    return redirect('samples:sample_list')


@admin_required
def project_create(request):
    if request.method == 'POST':
        form = ProjectForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, _('项目已新增。'))
            return redirect('samples:sample_create')
    else:
        form = ProjectForm()
    return render(request, 'samples/sample_form.html', {'form': form, 'title': _('新增项目')})


# ============ 入库登记 ============
@login_required
def stock_in(request):
    result = None
    if request.method == 'POST':
        form = StockInForm(request.POST)
        if form.is_valid():
            sn = form.cleaned_data['sn'].strip()
            sample = Sample.objects.filter(sn=sn).first()
            if sample is None:
                messages.error(request, _('未找到 SN「{}」对应的样品，请先在「新增样品」中登记。').format(sn))
            else:
                old_location = sample.location
                new_location = form.cleaned_data['location'] or old_location
                if sample.status != Sample.STATUS_IN or new_location != old_location:
                    sample.location = new_location
                    sample.status = Sample.STATUS_IN
                    sample.operator = request.user.display_name or request.user.username
                    sample.save()
                    StockLog.objects.create(
                        sample=sample,
                        sample_sn=sample.sn,
                        type=StockLog.TYPE_IN,
                        operator=request.user,
                        operator_name=request.user.display_name or request.user.username,
                        from_location=old_location, to_location=new_location,
                        remark=_('入库登记'),
                    )
                result = {'sn': sn, 'sample': sample, 'action': 'in'}
                messages.success(request, _('SN「{}」已入库。').format(sn))
            form = StockInForm()  # 清空，便于连续扫描
    else:
        form = StockInForm()
    return render(request, 'samples/stock_in.html', {'form': form, 'result': result})


# ============ 出库登记（扫码弹出信息 + 修改 Location） ============
@login_required
def stock_out(request):
    """GET ?sn=xxx：查询样品并弹出信息；POST：确认出库并更新 Location。"""
    locations = Location.objects.values_list('name', flat=True)

    if request.method == 'POST':
        sample_id = request.POST.get('sample_id')
        new_location = request.POST.get('location', '').strip()
        sample = Sample.objects.filter(pk=sample_id).first() if sample_id else None
        if sample is None:
            messages.error(request, _('样品不存在或已被删除，请重新扫描。'))
            return redirect('samples:stock_out')
        if not new_location or not Location.objects.filter(name=new_location).exists():
            messages.error(request, _('请选择管理员维护的有效 Location。'))
            return redirect('samples:stock_out')
        old_location = sample.location
        sample.location = new_location
        sample.status = Sample.STATUS_OUT
        sample.operator = request.user.display_name or request.user.username
        sample.save()
        StockLog.objects.create(
            sample=sample,
            sample_sn=sample.sn,
            type=StockLog.TYPE_OUT,
            operator=request.user,
            operator_name=request.user.display_name or request.user.username,
            from_location=old_location, to_location=new_location,
            remark=_('出库登记'),
        )
        messages.success(request, _('SN「{}」已出库，位置更新为「{}」。').format(sample.sn, new_location))
        return redirect('samples:stock_out')

    # GET 分支：扫描 SN 后展示该 SN 信息
    sn = request.GET.get('sn', '').strip()
    matched = None
    if sn:
        matched = Sample.objects.select_related('project').filter(sn=sn).first()
        if matched is None:
            messages.warning(request, _('未找到 SN「{}」对应的样品。').format(sn))

    form = StockOutForm(initial={'sn': sn})
    return render(request, 'samples/stock_out.html', {
        'form': form, 'matched': matched, 'locations': list(locations),
    })


# ============ 出入库流水 ============
@login_required
def stock_logs(request):
    qs = StockLog.objects.select_related('sample', 'operator').all()
    paginator = Paginator(qs, 20)
    page = paginator.get_page(request.GET.get('page'))
    return render(request, 'samples/stock_logs.html', {'page_obj': page})


# ============ 用户管理（仅管理员） ============
@admin_required
def user_list(request):
    users = User.objects.all().order_by('role', 'username')
    return render(request, 'samples/user_list.html', {
        'users': users, 'projects': Project.objects.all(), 'locations': Location.objects.all(),
    })


@admin_required
def user_create(request):
    if request.method == 'POST':
        form = UserForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, _('账号已创建。'))
            return redirect('samples:user_list')
    else:
        form = UserForm(initial={'role': User.ROLE_USER, 'is_active': True})
    return render(request, 'samples/user_form.html', {'form': form, 'title': _('新增账号')})


@admin_required
def user_update(request, pk):
    user = get_object_or_404(User, pk=pk)
    if user.is_superuser:
        messages.warning(request, _('超级管理员账号不可在此编辑。'))
        return redirect('samples:user_list')
    if request.method == 'POST':
        form = UserForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            messages.success(request, _('账号已更新。'))
            return redirect('samples:user_list')
    else:
        form = UserForm(instance=user)
    return render(request, 'samples/user_form.html', {'form': form, 'title': _('编辑账号'), 'user': user})


@admin_required
@require_POST
def user_delete(request, pk):
    user = get_object_or_404(User, pk=pk)
    if user == request.user:
        messages.error(request, _('不能删除当前登录账号。'))
        return redirect('samples:user_list')
    if user.is_superuser:
        messages.error(request, _('超级管理员账号不可删除。'))
        return redirect('samples:user_list')
    username = user.username
    user.delete()
    messages.success(request, _('账号「{}」已删除。').format(username))
    return redirect('samples:user_list')


# ============ 项目 / Location 字典管理（仅管理员） ============
@admin_required
def project_manage_create(request):
    form = ProjectForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, _('项目已添加。'))
        return redirect('samples:user_list')
    return render(request, 'samples/dictionary_form.html', {'form': form, 'title': _('新增项目')})


@admin_required
@require_POST
def project_manage_delete(request, pk):
    project = get_object_or_404(Project, pk=pk)
    if Sample.objects.filter(project=project).exists():
        messages.error(request, _('项目已有样品引用，不能删除。请先处理相关样品。'))
    else:
        project.delete()
        messages.success(request, _('项目已删除。'))
    return redirect('samples:user_list')


@admin_required
def location_manage_create(request):
    form = LocationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, _('Location 已添加。'))
        return redirect('samples:user_list')
    return render(request, 'samples/dictionary_form.html', {'form': form, 'title': _('新增 Location')})


@admin_required
@require_POST
def location_manage_delete(request, pk):
    location = get_object_or_404(Location, pk=pk)
    if (Sample.objects.filter(location=location.name).exists() or
            StockLog.objects.filter(Q(from_location=location.name) | Q(to_location=location.name)).exists()):
        messages.error(request, _('该 Location 已被样品或出入库流水引用，不能删除。'))
    else:
        location.delete()
        messages.success(request, _('Location 已删除。'))
    return redirect('samples:user_list')


# ============ Excel 导入导出 ============
@login_required
def excel_import(request):
    if request.method == 'POST':
        form = ExcelImportForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                import openpyxl
            except ImportError:
                messages.error(request, _('服务器未安装 openpyxl。'))
                form = ExcelImportForm()
                return render(request, 'samples/excel_import.html', {'form': form})
            upload = request.FILES['file']
            try:
                wb = openpyxl.load_workbook(upload, data_only=True)
            except Exception as exc:  # noqa: BLE001
                messages.error(request, _('无法解析 Excel 文件：{}').format(exc))
                return render(request, 'samples/excel_import.html', {'form': form})

            from .excel_io import import_records, parse_workbook
            records = parse_workbook(wb)
            if not records:
                messages.warning(request, _('未解析到有效数据行，请检查表头与首行数据。'))
            else:
                stats = import_records(records, upsert=form.cleaned_data['upsert'])
                messages.success(request, _('导入完成：{} 行，新增 {}，更新 {}，跳过 {}，失败 {}').format(
                    len(records), stats['created'], stats['updated'],
                    stats['skipped'], stats['errors'],
                ))
                return redirect('samples:sample_list')
    else:
        form = ExcelImportForm()
    return render(request, 'samples/excel_import.html', {'form': form})


@login_required
def excel_export(request):
    """导出（可带当前查询条件）全部样品为 .xlsx。"""
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill
    except ImportError:
        messages.error(request, _('服务器未安装 openpyxl。'))
        return redirect('samples:sample_list')

    # 应用查询条件，与列表一致
    qs = Sample.objects.select_related('project').all()
    form = SampleQueryForm(request.GET)
    if form.is_valid():
        data = form.cleaned_data
        if data.get('project'):
            qs = qs.filter(project=data['project'])
        if data.get('stage'):
            qs = qs.filter(stage=data['stage'])
        if data.get('sku'):
            qs = qs.filter(sku=data['sku'].strip())
        if data.get('sn'):
            qs = qs.filter(sn=data['sn'].strip())
        if data.get('location'):
            qs = qs.filter(location=data['location'].strip())
        if data.get('operator'):
            qs = qs.filter(operator=data['operator'].strip())
        if data.get('date'):
            qs = qs.filter(date=data['date'])
        if data.get('cfg'):
            qs = qs.filter(cfg__icontains=data['cfg'].strip())
        if data.get('dut'):
            qs = qs.filter(dut__icontains=data['dut'].strip())
        if data.get('source'):
            qs = qs.filter(source__icontains=data['source'].strip())
        if data.get('remark'):
            qs = qs.filter(remark__icontains=data['remark'].strip())
        if data.get('status'):
            qs = qs.filter(status=data['status'])

    headers = ['Project', 'Stage', 'SKU', 'CFG', 'DUT', 'SN', 'Location',
               'Source', 'Operator', 'Date', 'Remark', 'Status']
    status_labels = dict(Sample.STATUS_CHOICES)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = str(_('样品台账'))
    ws.append(headers)
    for s in qs:
        ws.append([
            s.project.name, s.stage, s.sku, s.cfg, s.dut, s.sn, s.location,
            s.source, s.operator,
            s.date.strftime('%Y-%m-%d') if s.date else '',
            s.remark, str(status_labels.get(s.status, s.status)),
        ])

    header_font = Font(bold=True, color='FFFFFF')
    header_fill = PatternFill('solid', fgColor='4F81BD')
    for cell in ws[1]:
        cell.font = header_font
        cell.fill = header_fill
    for idx, col in enumerate('ABCDEFGHIJKL', 1):
        ws.column_dimensions[col].width = max(12, len(str(headers[idx - 1])) * 2 + 4)

    filename = 'samples_{}.xlsx'.format(datetime.datetime.now().strftime('%Y%m%d_%H%M%S'))
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = 'attachment; filename="{}"'.format(filename)
    wb.save(response)
    return response
