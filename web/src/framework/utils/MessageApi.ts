import type {MessageInstance, MessageType} from 'antd/es/message/interface';

let messageInstance: MessageInstance | null = null;
const pendingCalls: Array<(instance: MessageInstance) => void> = [];

function createPendingMessage(): MessageType {
    const close = () => {};
    const promise = Promise.resolve(false);
    return Object.assign(close, {then: promise.then.bind(promise)}) as unknown as MessageType;
}

function enqueueMessage(run: (instance: MessageInstance) => MessageType): MessageType {
    if (messageInstance) {
        return run(messageInstance);
    }
    pendingCalls.push(instance => {
        run(instance);
    });
    return createPendingMessage();
}

const messageApi: MessageInstance = {
    open: (...args) => enqueueMessage(instance => instance.open(...args)),
    info: (...args) => enqueueMessage(instance => instance.info(...args)),
    success: (...args) => enqueueMessage(instance => instance.success(...args)),
    error: (...args) => enqueueMessage(instance => instance.error(...args)),
    warning: (...args) => enqueueMessage(instance => instance.warning(...args)),
    loading: (...args) => enqueueMessage(instance => instance.loading(...args)),
    destroy: key => {
        if (messageInstance) {
            messageInstance.destroy(key);
        }
    },
};

export function setMessageApi(instance?: MessageInstance) {
    messageInstance = instance ?? null;
    if (!messageInstance) {
        return;
    }
    const current = messageInstance;
    pendingCalls.splice(0).forEach(call => call(current));
}

export function getMessageApi(): MessageInstance {
    return messageApi;
}
