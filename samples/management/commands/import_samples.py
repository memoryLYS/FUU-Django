from django.core.management.base import BaseCommand, CommandError
from django.utils.translation import gettext_lazy as _

class Command(BaseCommand):
    help = _('从 Excel 文件导入实验室样品数据（以 SN 为主键，支持 upsert）')

    def add_arguments(self, parser):
        parser.add_argument('path', help='要导入的 .xlsx 文件路径')
        parser.add_argument('--no-upsert', action='store_true',
                            help=_('已存在的 SN 跳过，不更新'))

    def handle(self, *args, **options):
        path = options['path']
        try:
            import openpyxl
        except ImportError:
            raise CommandError('请先安装 openpyxl：pip install openpyxl')

        try:
            wb = openpyxl.load_workbook(path, data_only=True)
        except Exception as exc:  # noqa: BLE001
            raise CommandError(-('无法打开文件 {}：{}').format(path, exc))

        from samples.excel_io import parse_workbook, import_records

        records = parse_workbook(wb)
        if not records:
            self.stdout.write(self.style.WARNING(_('未解析到有效数据行，请检查表头与首行数据。')))
            return

        stats = import_records(records, upsert=not options['no_upsert'])
        self.stdout.write(self.style.SUCCESS(
            _('导入完成：共 {} 行，新增 {}，更新 {}，跳过 {}，失败 {}').format(
                len(records), stats['created'], stats['updated'],
                stats['skipped'], stats['errors'],
            )
        ))
