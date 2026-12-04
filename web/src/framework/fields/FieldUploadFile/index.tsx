import React from "react";
import {Modal, Upload} from "antd";
import type {UploadChangeParam, UploadFile, UploadProps} from "antd";
import UploadOutlined from '@ant-design/icons/UploadOutlined';
import {ViewFile} from "../../views";
import {getMessageApi, ObjectUtils, UrlUtils} from "../../utils";
import {DirectUploader} from "./DirectUploader";
import type {FieldProps} from '../types';

export type SysUploadFile = UploadFile & { objectName?: string };

export interface FieldUploadFileProps extends FieldProps<string> {
    maxCount?: number;
    listType?: UploadProps['listType'];
    accept?: string;
    isPublic?: boolean;
    onFileChange?: (fileList: SysUploadFile[]) => void;
}

interface FieldUploadFileState {
    maxCount: number;
    fileList: SysUploadFile[];
    value: string | null;
    accept?: string;
    isPublic?: boolean;
}

export class FieldUploadFile extends React.Component<FieldUploadFileProps, FieldUploadFileState & { errorTitle?: string; errorContent?: string; previewObjectName?: string }> {
    state: FieldUploadFileState & { errorTitle?: string; errorContent?: string; previewObjectName?: string } = {
        maxCount: 1,
        isPublic: true,

        fileList: [],
        value: null,
    };

    constructor(props: FieldUploadFileProps) {
        super(props);
        ObjectUtils.copyPropertyIfPresent(props, this.state);
        this.state.fileList = this.convertInputToComponentValue(this.state.value);
    }

    componentDidUpdate(prevProps: FieldUploadFileProps) {
        const next: Partial<FieldUploadFileState> = {};
        if (this.props.maxCount !== prevProps.maxCount) next.maxCount = this.props.maxCount;
        if (this.props.isPublic !== prevProps.isPublic) next.isPublic = this.props.isPublic;

        const prevValue = prevProps.value ?? null;
        const curValue = this.props.value ?? null;
        if (curValue !== prevValue && curValue !== this.state.value) {
            next.fileList = this.convertInputToComponentValue(curValue);
            next.value = curValue;
        }

        if (Object.keys(next).length > 0) this.setState(next);
    }

    convertInputToComponentValue(value: string | null | undefined): SysUploadFile[] {
        const list: SysUploadFile[] = [];
        if (value && value.length > 0) {
            const arr = value.split(",");
            for (const objectName of arr) {
                const url = UrlUtils.contextPath('/file/' + objectName);
                const file = {objectName, url, uid: objectName, name: objectName, status: 'done', fileName: objectName} as SysUploadFile;
                list.push(file);
            }
        }

        return list;
    }

    convertComponentValueToOutput(fileList: SysUploadFile[]): string[] {
        const objectNames: string[] = [];
        for (const f of fileList) {
            if (f.status === 'done') {
                if (f.response) {
                    const ajaxResult = f.response;
                    if (ajaxResult.success) {
                        const {objectName} = ajaxResult.data;
                        f.objectName = objectName;
                        objectNames.push(objectName);
                    } else {
                        this.setState({errorTitle: '上传文件失败', errorContent: ajaxResult.message});
                    }
                } else {
                    objectNames.push(f.objectName as string);
                }
            }
        }
        return objectNames;
    }

    handleChange = ({fileList, file}: UploadChangeParam<SysUploadFile>) => {
        const rs = file.response;
        if (rs?.success === false) {
            this.setState({errorTitle: '上传失败', errorContent: rs.message});
            return;
        }

        if (file.status === 'done' && rs?.success) {
            getMessageApi().success(`文件「${rs.data?.name || ''}」上传成功`);
        }

        const newIds = this.convertComponentValueToOutput(fileList);
        const value = newIds.join(',');
        this.setState({fileList, value});

        if (newIds.length > 0 && this.props.onFileChange) {
            this.props.onFileChange(fileList);
        }
        if (this.props.onChange) {
            this.props.onChange(value);
        }
    };

    handlePreview = (file) => {
        this.setState({previewObjectName: file.objectName});
    };

    handleCustomRequest = async (options: any) => {
        const {file, onProgress, onSuccess, onError} = options;
        try {
            const rs = await DirectUploader.upload({
                file: file as File,
                isPublic: this.state.isPublic,
                onProgress: (percent) => {
                    if (onProgress) {
                        onProgress({percent});
                    }
                },
            });
            if (onSuccess) {
                onSuccess(rs, file);
            }
        } catch (e: any) {
            const msg = (e && e.message) || '上传失败';
            if (onError) {
                onError(e instanceof Error ? e : new Error(msg));
            }
        }
    };

    render() {
        return <>
            {this.getUpload()}
            <Modal open={!!this.state.errorTitle} title={this.state.errorTitle} okText="确定"
                   onCancel={() => this.setState({errorTitle: undefined})}
                   onOk={() => this.setState({errorTitle: undefined})}>
                {this.state.errorContent}
            </Modal>
            <Modal open={!!this.state.previewObjectName} title="文件预览" width="80vw" footer={null}
                   onCancel={() => this.setState({previewObjectName: undefined})}>
                {this.state.previewObjectName && <ViewFile value={this.state.previewObjectName} height='70vh'/>}
            </Modal>
        </>
    }

    getUpload = () => {
        const {accept, fileList, maxCount} = this.state;

        return <Upload
            customRequest={this.handleCustomRequest}
            listType={this.props.listType || 'picture-card'}
            fileList={fileList}
            onChange={this.handleChange}
            multiple={false}
            accept={accept}
            maxCount={maxCount}
            onPreview={this.handlePreview}
        >
            {this.renderButton()}

        </Upload>;
    };

    renderButton = () => {
        const {fileList, maxCount} = this.state;
        if (fileList.length >= maxCount) {
            return null;
        }

        return <>
            <UploadOutlined/>
            <div className="ant-upload-text">选择文件</div>
        </>;
    };
}
