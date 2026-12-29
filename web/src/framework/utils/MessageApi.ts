import type {MessageInstance, MessageType} from 'antd/es/message/interface';

let messageInstance: MessageInstance | null = null;
const pendingCalls: Array<(instance: MessageInstance) => void> = [];

function enqueueMessage(run: (instance: MessageInstance) => MessageType): MessageType {
    if (messageInstance) {
        return run(messageInstance);
    }
    let real: MessageType | null = null;
    let closed = false;
    let resolveClosed: (value: boolean) => void = () => {};
    const closedPromise = new Promise<boolean>(resolve => {
        resolveClosed = resolve;
    });
    const syncClosed = (result: MessageType) => {
        result.then(value => resolveClosed(value));
    };
    const close = () => {
        if (closed) return;
        closed = true;
        if (real) {
            real();
        }
    };
    pendingCalls.push(instance => {
        const result = run(instance);
        real = result;
        if (closed) {
            result();
        }
        syncClosed(result);
    });
    return Object.assign(close, {
        then: closedPromise.then.bind(closedPromise),
    }) as unknown as MessageType;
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
