import {defineConfig, loadEnv} from 'vite';
import react from '@vitejs/plugin-react';
import openAdmin from './vite-plugin/index.js';

export default defineConfig(({mode, command}) => {
    const env = loadEnv(mode, process.cwd(), '');
    const serverPort = env.SERVER_PORT;
    const port = Number(env.PORT);
    const backendTarget = `http://127.0.0.1:${serverPort}`;
    console.log('前端端口' + port + ', 后端端口' + serverPort)

    return {
        plugins: [react(), openAdmin()],
        base: command === 'build' ? './' : '/',
        server: {
            host: '0.0.0.0',
            port: port,
            proxy: {
                '/api': {target: backendTarget, changeOrigin: false, ws: true},
            },
        },
    };
});