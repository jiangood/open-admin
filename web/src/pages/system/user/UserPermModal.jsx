import {App, Form, Modal} from 'antd';
import React from 'react';
import {FieldDictSelect, FieldRemoteSelect, FieldSysOrgTree, HttpClient} from "../../../framework";


const UserPerm = React.forwardRef(function UserPerm({onOk}, ref) {
    const {message} = App.useApp();
    const [visible, setVisible] = React.useState(false);
    const [confirmLoading, setConfirmLoading] = React.useState(false);
    const [formValues, setFormValues] = React.useState({dataPermType: null});
    const formRef = React.useRef(null);

    React.useImperativeHandle(ref, () => ({
        show(item) {
            setVisible(true)
            HttpClient.get('sys-user/get-perm-info', {id: item.id}).then(rs => {
                setFormValues(rs.data)
                formRef.current.setFieldsValue(rs.data)
            })
        }
    }), []);

    const handleSave = (values) => {
        values.grantOrgIdList = undefined;

        setConfirmLoading(true)

        HttpClient.post('sys-user/grant-perm', values, null, {autoShowErrorMessage: false}).then((rs) => {
            message.success(rs?.message || '保存成功')
            setVisible(false)
            setConfirmLoading(false)
            onOk?.()
        }).catch(e => {
            message.error(HttpClient.errToMsg(e))
            setConfirmLoading(false)
        })
    }

    return <Modal
        title="授权"
        destroyOnHidden
        width={600}
        open={visible}
        confirmLoading={confirmLoading}
        onCancel={() => setVisible(false)}
        onOk={() => formRef.current.submit()}
    >

        <Form ref={formRef}
              onFinish={handleSave}
              onValuesChange={(change, values) => {
                  setFormValues(values)
              }}
              labelCol={{flex: '100px'}}
        >
            <Form.Item name='id' noStyle></Form.Item>
            <Form.Item label='角色' name='roleIds' rules={[{required: true}]}>
                <FieldRemoteSelect url='sys-role/options' multiple />
            </Form.Item>
            <Form.Item label='数据权限' name='dataPermType' rules={[{required: true}]}>
                <FieldDictSelect typeCode='dataPermType'/>
            </Form.Item>


            {formValues.dataPermType === 'CUSTOM' &&
                <Form.Item label='组织机构' name='orgIds'>
                    <FieldSysOrgTree/>
                </Form.Item>
            }


        </Form>


    </Modal>
});

export default UserPerm;
