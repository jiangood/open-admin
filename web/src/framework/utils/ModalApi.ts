import {Modal} from 'antd';
import type {ModalStaticFunctions} from 'antd/es/modal/confirm';

export type ModalApi = Pick<ModalStaticFunctions, 'info' | 'success' | 'error' | 'warning' | 'confirm'>;

let modalInstance: ModalApi = Modal;

export function setModalApi(instance?: ModalApi) {
    modalInstance = instance ?? Modal;
}

export function getModalApi(): ModalApi {
    return modalInstance;
}
