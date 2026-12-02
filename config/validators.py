import re
from django.core.exceptions import ValidationError
class ComplexityValidator:
    def validate(self,password,user = None):
        if not re.search(r"[A-Z]",password):
            raise ValidationError("密码必须包含大写字母",code = "password_no_upper")
        if not re.search(r"[a-z]",password):
            raise ValidationError("密码必须包含小写字母",code = "password_no_lower")
        if not re.search(r"[0-1]",password):
            raise ValidationError("密码必须包含数字",code = "password_no_digit")
        if not re.search(r"[~!@#$%^&*()_+]",password):
            raise ValidationError("密码必须包含特殊字符",code = "password_no_symbol")

    def get_help_text(self):
        return "密码需至少包含大写字母、小写字母、数字和特殊字符各一个"