import {message as staticMessage} from 'antd';
import type {MessageInstance} from 'antd/es/message/interface';

let messageInstance: MessageInstance = staticMessage;

export function setMessageApi(instance?: MessageInstance) {
    messageInstance = instance ?? staticMessage;
}

export function getMessageApi(): MessageInstance {
    return messageInstance;
}
