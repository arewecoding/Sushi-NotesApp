import type { NoteBlock, NoteBlockData } from "$lib/ipc/clients/_apiTypes";
import registryJson from "../../../../../src-tauri/src-python/sushi/domains/notes/block-plugin-registry.json";

type RenderStatus = "available" | "planned" | "unavailable";

interface RendererCapability {
    status: RenderStatus;
    adapter: string | null;
}

interface ResponsibilitySignature {
    signature: string;
}

interface RenderResponsibility extends ResponsibilitySignature {
    fullPage: RendererCapability;
    smallMode: RendererCapability;
}

export interface BlockPluginDescriptor {
    pluginId: string;
    blockType: string;
    version: string;
    dataSchema: {
        required: Record<string, string>;
        defaults: Record<string, unknown>;
    };
    contract: {
        render: RenderResponsibility;
        serialize: ResponsibilitySignature;
        deserialize: ResponsibilitySignature;
        version: ResponsibilitySignature;
    };
}

interface BlockPluginRegistry {
    schemaVersion: number;
    plugins: BlockPluginDescriptor[];
}

const REQUIRED_RESPONSIBILITIES = [
    "render",
    "serialize",
    "deserialize",
    "version",
] as const;

function isRecord(value: unknown): value is Record<string, unknown> {
    return typeof value === "object" && value !== null && !Array.isArray(value);
}

function requireString(value: unknown, label: string): string {
    if (typeof value !== "string" || value.trim().length === 0) {
        throw new Error(`${label} must be a non-empty string`);
    }
    return value;
}

function parseRenderer(value: unknown, label: string): RendererCapability {
    if (!isRecord(value)) throw new Error(`${label} must be an object`);
    const status = requireString(value.status, `${label}.status`) as RenderStatus;
    if (!["available", "planned", "unavailable"].includes(status)) {
        throw new Error(`${label}.status is invalid`);
    }
    const adapter = value.adapter;
    if (adapter !== null && typeof adapter !== "string") {
        throw new Error(`${label}.adapter must be a string or null`);
    }
    if (status === "available" && !adapter) {
        throw new Error(`${label}.adapter is required when available`);
    }
    return { status, adapter };
}

function parseDescriptor(value: unknown, index: number): BlockPluginDescriptor {
    if (!isRecord(value)) throw new Error(`plugins[${index}] must be an object`);
    if (!isRecord(value.dataSchema)) {
        throw new Error(`plugins[${index}].dataSchema must be an object`);
    }
    if (!isRecord(value.dataSchema.required) || !isRecord(value.dataSchema.defaults)) {
        throw new Error(`plugins[${index}].dataSchema fields must be objects`);
    }
    if (!isRecord(value.contract)) {
        throw new Error(`plugins[${index}].contract must be an object`);
    }

    for (const responsibility of REQUIRED_RESPONSIBILITIES) {
        const entry = value.contract[responsibility];
        if (!isRecord(entry)) {
            throw new Error(`plugins[${index}].contract.${responsibility} must be an object`);
        }
        requireString(entry.signature, `plugins[${index}].contract.${responsibility}.signature`);
    }

    const render = value.contract.render as Record<string, unknown>;
    return {
        pluginId: requireString(value.pluginId, `plugins[${index}].pluginId`),
        blockType: requireString(value.blockType, `plugins[${index}].blockType`),
        version: requireString(value.version, `plugins[${index}].version`),
        dataSchema: {
            required: value.dataSchema.required as Record<string, string>,
            defaults: value.dataSchema.defaults,
        },
        contract: {
            render: {
                signature: requireString(render.signature, `plugins[${index}].contract.render.signature`),
                fullPage: parseRenderer(render.fullPage, `plugins[${index}].contract.render.fullPage`),
                smallMode: parseRenderer(render.smallMode, `plugins[${index}].contract.render.smallMode`),
            },
            serialize: value.contract.serialize as ResponsibilitySignature,
            deserialize: value.contract.deserialize as ResponsibilitySignature,
            version: value.contract.version as ResponsibilitySignature,
        },
    };
}

function parseRegistry(value: unknown): BlockPluginRegistry {
    if (!isRecord(value) || value.schemaVersion !== 1 || !Array.isArray(value.plugins)) {
        throw new Error("Unsupported block/plugin registry schema");
    }
    const plugins = value.plugins.map(parseDescriptor);
    if (plugins.length === 0) throw new Error("Block/plugin registry is empty");
    if (new Set(plugins.map((plugin) => plugin.pluginId)).size !== plugins.length) {
        throw new Error("Block/plugin registry contains duplicate plugin IDs");
    }
    if (new Set(plugins.map((plugin) => plugin.blockType)).size !== plugins.length) {
        throw new Error("Block/plugin registry contains duplicate block types");
    }
    return { schemaVersion: value.schemaVersion, plugins };
}

export const blockPluginRegistry = parseRegistry(registryJson);

export function getBlockPlugin(pluginId: string): BlockPluginDescriptor {
    const descriptor = blockPluginRegistry.plugins.find(
        (plugin) => plugin.pluginId === pluginId,
    );
    if (!descriptor) throw new Error(`Unknown block plugin: ${pluginId}`);
    return descriptor;
}

export const markdownPlugin = getBlockPlugin("core.markdown");

export function isMarkdownBlock(block: Pick<NoteBlock, "type">): boolean {
    return block.type === markdownPlugin.blockType;
}

function normalizeMarkdownData(data: NoteBlockData): NoteBlockData {
    const content = data.content ?? markdownPlugin.dataSchema.defaults.content;
    const format = data.format ?? markdownPlugin.dataSchema.defaults.format;
    if (typeof content !== "string" || format !== "markdown") {
        throw new Error("Invalid core.markdown block data");
    }
    return { ...data, content, format };
}

export function deserializeBlockForEditing(block: NoteBlock): NoteBlock {
    if (!isMarkdownBlock(block)) return block;
    const version = block.version === "1" ? markdownPlugin.version : block.version || markdownPlugin.version;
    if (version !== markdownPlugin.version) {
        throw new Error(`Unsupported core.markdown version: ${version}`);
    }
    return { ...block, version, data: normalizeMarkdownData(block.data) };
}

export function serializeBlockForPersistence(
    block: NoteBlock,
    content: string,
): NoteBlock {
    if (!isMarkdownBlock(block)) return block;
    return {
        ...deserializeBlockForEditing(block),
        data: normalizeMarkdownData({ ...block.data, content }),
    };
}
