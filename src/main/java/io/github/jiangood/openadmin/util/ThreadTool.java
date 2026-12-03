package io.github.jiangood.openadmin.util;

import org.springframework.beans.factory.DisposableBean;
import org.springframework.stereotype.Component;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

@Component
public class ThreadTool implements DisposableBean {
    private static final long CLOSE_WAIT_MS = 5_000;

    private static final class AsyncExecutorHolder {
        static final ExecutorService INSTANCE = new ThreadPoolExecutor(
                4, 16,
                60L, TimeUnit.SECONDS,
                new LinkedBlockingQueue<>(256),
                new ThreadPoolExecutor.AbortPolicy()
        );
    }

    public static void execute(Runnable runnable) {
        AsyncExecutorHolder.INSTANCE.execute(runnable);
    }

    public static ThreadFactory daemon(String prefix) {
        AtomicInteger seq = new AtomicInteger();
        return r -> {
            Thread t = new Thread(r, prefix + "-" + seq.incrementAndGet());
            t.setDaemon(true);
            return t;
        };
    }

    public static ThreadFactory daemonFixed(String name) {
        return r -> {
            Thread t = new Thread(r, name);
            t.setDaemon(true);
            return t;
        };
    }

    public static ScheduledExecutorService singleScheduler(String name) {
        return Executors.newSingleThreadScheduledExecutor(daemonFixed(name));
    }

    public static ExecutorService singleWorker(String name) {
        return Executors.newSingleThreadExecutor(daemonFixed(name));
    }

    public static ThreadPoolExecutor boundedPool(String prefix, int threads, int queueCapacity) {
        ThreadPoolExecutor pool = new ThreadPoolExecutor(
                threads, threads, 60L, TimeUnit.SECONDS,
                new LinkedBlockingQueue<>(queueCapacity), daemon(prefix),
                new ThreadPoolExecutor.AbortPolicy());
        pool.allowCoreThreadTimeOut(true);
        return pool;
    }

    public static void close(ExecutorService executor) {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(CLOSE_WAIT_MS, TimeUnit.MILLISECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            executor.shutdownNow();
        }
    }

    public static void closeNow(ExecutorService executor) {
        executor.shutdownNow();
    }

    public static void sleepQuietly(long millis) {
        try {
            Thread.sleep(millis);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    @Override
    public void destroy() {
        AsyncExecutorHolder.INSTANCE.shutdown();
        try {
            if (!AsyncExecutorHolder.INSTANCE.awaitTermination(10, TimeUnit.SECONDS)) {
                AsyncExecutorHolder.INSTANCE.shutdownNow();
            }
        } catch (InterruptedException e) {
            AsyncExecutorHolder.INSTANCE.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
