import re
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
class ComplexityValidator:
    def __init__(self, min_length=8):
        self.min_length = min_length

    def validate(self, password, user=None):
        if len(password) < self.min_length:
            raise ValidationError(
                f"密码长度不能少于 {self.min_length} 位",
                code="password_too_short",
            )
        if not re.search(r"[A-Z]", password):
            raise ValidationError(_("密码必须包含大写字母"), code="password_no_upper")
        if not re.search(r"[a-z]", password):
            raise ValidationError(_("密码必须包含小写字母"), code="password_no_lower")
        if not re.search(r"[0-9]", password):
            raise ValidationError(_("密码必须包含数字"), code="password_no_digit")
        if not re.search(r"[^A-Za-z0-9]", password):
            raise ValidationError(_("密码必须包含特殊字符"), code="password_no_symbol")

    def get_help_text(self):
        return f"密码长度至少 {self.min_length} 位，需包含大写字母、小写字母、数字和特殊字符各一个"
