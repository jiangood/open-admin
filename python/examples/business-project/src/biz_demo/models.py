from open_admin import AuditMixin, Base
from sqlalchemy import Column, Integer, String


class BizOrder(AuditMixin, Base):
    __tablename__ = "biz_order"

    order_no = Column(String(50), unique=True, nullable=False)
    customer_name = Column(String(100), nullable=False)
    amount = Column(Integer, nullable=False, default=0)
    remark = Column(String(255), nullable=True)
