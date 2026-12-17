from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select

from open_admin import (
    BusinessException,
    DbSession,
    apply_sort,
    get_current_user,
    ok,
    page_params,
    page_payload,
    paginate,
    require_perm,
    write_log,
)
from biz_demo.models import BizOrder

router = APIRouter(prefix="/biz-order", dependencies=[Depends(get_current_user)])


@router.get("/page")
def page(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("biz-order:read")),
):
    stmt = select(BizOrder)
    search = (request.query_params.get("searchText") or "").strip()
    if search:
        stmt = stmt.where(BizOrder.customer_name.like(f"%{search}%"))
    stmt = apply_sort(
        stmt,
        request,
        {"orderNo": BizOrder.order_no, "customerName": BizOrder.customer_name, "createTime": BizOrder.create_time},
        ("createTime", "desc"),
    )
    page_no, size = page_params(request)
    rows, total = paginate(db, stmt, page_no, size)
    content = [
        {
            "id": row.id,
            "orderNo": row.order_no,
            "customerName": row.customer_name,
            "amount": row.amount,
            "remark": row.remark,
            "createTime": row.create_time.strftime("%Y-%m-%d %H:%M:%S") if row.create_time else None,
        }
        for row in rows
    ]
    return ok(page_payload(content, total, page_no, size))


@router.post("/create")
async def create(
    request: Request,
    db: DbSession,
    _user=Depends(require_perm("biz-order:create")),
):
    payload = await request.json()
    order_no = str(payload.get("orderNo") or "").strip()
    customer_name = str(payload.get("customerName") or "").strip()
    if not order_no or not customer_name:
        raise BusinessException("订单号和客户名称不能为空")
    if db.execute(select(BizOrder).where(BizOrder.order_no == order_no)).scalar_one_or_none():
        raise BusinessException("订单号已存在")
    row = BizOrder(
        order_no=order_no,
        customer_name=customer_name,
        amount=int(payload.get("amount") or 0),
        remark=payload.get("remark"),
    )
    db.add(row)
    db.flush()
    write_log(db, "业务订单-创建", f"创建订单「{order_no}」", request=request, params=payload)
    return ok(row.id, msg="创建成功")
