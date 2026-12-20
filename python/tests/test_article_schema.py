from __future__ import annotations

from open_admin.schemas.article import ArticleCreateIn, ArticleUpdateIn, ArticleVO


def test_article_input_aliases_and_fields_set():
    payload = ArticleUpdateIn.model_validate(
        {"id": 7, "mainImage": "a.jpg", "seq": "bad", "enabled": None, "unknown": 1}
    )
    assert payload.id == "7"
    assert payload.main_image == "a.jpg"
    assert payload.seq == 0
    assert payload.enabled is None
    assert payload.model_fields_set == {"id", "main_image", "seq", "enabled"}
    assert payload.model_dump(by_alias=True, exclude_unset=True) == {
        "id": "7",
        "mainImage": "a.jpg",
        "seq": 0,
        "enabled": None,
    }

    create = ArticleCreateIn.model_validate({})
    assert create.code is None and create.seq is None and create.enabled is None


def test_article_output_uses_camel_case():
    vo = ArticleVO(
        id="a1",
        create_time="2026-01-01 00:00:00",
        code="news",
        title="标题",
        position="NONE",
        seq=1,
        enabled=True,
        create_user_label="管理员",
    )
    assert vo.model_dump(by_alias=True)["createTime"] == "2026-01-01 00:00:00"
    assert vo.model_dump(by_alias=True)["createUserLabel"] == "管理员"


def test_dict_input_aliases_and_defaults():
    from open_admin.schemas.dict import DictItemVO, DictTypeCreateIn

    payload = DictTypeCreateIn.model_validate(
        {"typeCode": " orderState ", "seq": "bad", "enabled": None}
    )
    assert payload.type_code == " orderState "
    assert payload.seq == 0
    assert payload.enabled is False
    assert payload.model_fields_set == {"type_code", "seq", "enabled"}

    absent = DictTypeCreateIn.model_validate({})
    assert absent.enabled is None and absent.seq is None

    item = DictItemVO(id="1", code="A", label="甲", type_code="orderState", uid="orderState-A")
    assert item.model_dump(by_alias=True)["typeCode"] == "orderState"


def test_api_error_defaults():
    from open_admin.core.response import (
        ApiError,
        BusinessException,
        ForbiddenException,
        UnauthorizedException,
    )

    assert (ApiError().code, ApiError().http_status) == (500, 200)
    custom = BusinessException("编码已存在", 10001)
    assert (custom.code, custom.http_status, custom.message) == (10001, 200, "编码已存在")
    assert (UnauthorizedException().code, UnauthorizedException().http_status) == (401, 401)
    assert (ForbiddenException().code, ForbiddenException().http_status) == (403, 200)


def test_org_input_aliases_and_leader_resolution():
    from open_admin.schemas.org import OrgCreateIn, OrgUpdateIn

    payload = OrgUpdateIn.model_validate(
        {
            "id": 2,
            "pid": "",
            "name": "研发部",
            "type": "2",
            "enabled": None,
            "seq": "x",
            "leader": {"id": 123},
        }
    )
    assert payload.id == "2"
    assert payload.pid == ""
    assert payload.type == 2
    assert payload.enabled is False
    assert payload.seq == 0
    assert payload.resolved_leader_id() == "123"
    assert {"id", "pid", "name", "type", "enabled", "seq", "leader"} <= payload.model_fields_set

    by_id = OrgUpdateIn.model_validate({"id": "1", "leaderId": 456})
    assert by_id.resolved_leader_id() == "456"
    assert OrgCreateIn.model_validate({}).resolved_leader_id() is None


def test_role_input_aliases_and_grant_users():
    from open_admin.schemas.role import RoleCreateIn, RoleGrantUsersIn, RoleSavePermsIn

    payload = RoleCreateIn.model_validate(
        {"name": 12, "code": "reader", "enabled": None, "unknown": True}
    )
    assert payload.name == "12"
    assert payload.enabled is False
    assert payload.model_fields_set == {"name", "code", "enabled"}
    assert RoleCreateIn.model_validate({}).enabled is None

    grant = RoleGrantUsersIn.model_validate({"id": 1, "userIdList": ["u1", "u2"]})
    assert grant.id == "1"
    assert grant.user_id_list == ["u1", "u2"]

    perms = RoleSavePermsIn.model_validate(
        {"id": 2, "perms": ["article:read"], "menus": ["article"]}
    )
    assert perms.id == "2"
    assert perms.perms == ["article:read"]


def test_user_input_aliases_and_center_models():
    from open_admin.schemas.user import (
        CenterUpdatePwdIn,
        SessionKickIn,
        UserCreateIn,
        UserGrantPermIn,
        UserUpdateIn,
    )

    create = UserCreateIn.model_validate(
        {"account": 123, "orgId": "", "unitId": None, "enabled": None, "dataPermType": ""}
    )
    assert create.account == "123"
    assert create.org_id is None and create.unit_id is None
    assert create.enabled is False
    assert UserCreateIn.model_validate({}).enabled is None

    update = UserUpdateIn.model_validate({"id": 5, "orgId": "2", "name": "改名"})
    assert update.id == "5"
    assert update.org_id == "2"
    assert update.model_fields_set == {"id", "org_id", "name"}

    grant = UserGrantPermIn.model_validate(
        {"id": "u1", "grantOrgIdList": ["1", "2"], "roleIds": "r1,r2"}
    )
    assert grant.grant_org_id_list == ["1", "2"]
    assert grant.role_ids == "r1,r2"

    pwd = CenterUpdatePwdIn.model_validate({"oldPassword": "a", "newPassword": "b"})
    assert pwd.old_password == "a" and pwd.new_password == "b"
    assert SessionKickIn.model_validate({"id": 9}).id == "9"


def test_remaining_api_models():
    from open_admin.schemas.config import ConfigResetIn, ConfigUpdateIn
    from open_admin.schemas.file import (
        DirectUploadPrepareIn,
        FileIdsIn,
        FileVO,
    )
    from open_admin.schemas.job import JobCreateIn, JobUpdateIn
    from open_admin.schemas.log import LogVO, OnlineSessionVO
    from open_admin.schemas.shell import SwitchOrgIn
    from open_admin.schemas.task import TaskVO

    file_payload = DirectUploadPrepareIn.model_validate(
        {"originName": "a.txt", "size": "12", "isPublic": False, "contentType": "text/plain"}
    )
    assert file_payload.origin_name == "a.txt"
    assert file_payload.size == 12
    assert file_payload.is_public is False
    assert FileIdsIn.model_validate(["a", 1]).root == ["a", 1]

    file_vo = FileVO(id="f1", object_name="public/a.txt", size=3, size_info="3B")
    assert file_vo.model_dump(by_alias=True)["objectName"] == "public/a.txt"
    assert file_vo.model_dump(by_alias=True)["sizeInfo"] == "3B"

    job = JobCreateIn.model_validate({"name": "j", "jobClass": "m.C", "enabled": None})
    assert job.enabled is False
    assert JobCreateIn.model_validate({}).enabled is None
    update = JobUpdateIn.model_validate({"id": 1, "jobData": {"a": 1}})
    assert update.id == "1" and update.job_data == {"a": 1}

    log = LogVO(id="l1", operation="登录", operation_time="2026-01-01 00:00:00")
    assert log.model_dump(by_alias=True)["operationTime"] == "2026-01-01 00:00:00"
    session = OnlineSessionVO(
        id="s1", session_id="s1", user_id="u1", inner_ip=True, current=True
    )
    dumped = session.model_dump(by_alias=True)
    assert dumped["sessionId"] == "s1" and dumped["innerIp"] is True

    task = TaskVO(id="t1", log_id="log1", time_spend=5)
    assert task.model_dump(by_alias=True)["logId"] == "log1"

    assert SwitchOrgIn.model_validate({"orgId": 2}).org_id == "2"
    assert ConfigUpdateIn.model_validate({"values": [{"key": "a"}]}).values == [{"key": "a"}]
    assert ConfigResetIn.model_validate({"keys": ["a"]}).keys == ["a"]
