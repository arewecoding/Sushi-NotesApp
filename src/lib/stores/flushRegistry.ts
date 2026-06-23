let activeFlushes = 0;
let resolvePromise: (() => void) | null = null;

export function registerFlushStart() {
    activeFlushes++;
}

export function registerFlushComplete() {
    activeFlushes--;
    if (activeFlushes === 0 && resolvePromise) {
        resolvePromise();
        resolvePromise = null;
    }
}

export function allFlushesComplete(): Promise<void> {
    if (activeFlushes === 0) return Promise.resolve();
    return new Promise(resolve => {
        resolvePromise = resolve;
    });
}
