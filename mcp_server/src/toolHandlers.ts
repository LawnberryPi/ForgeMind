import { z } from "zod";
import { BridgeClient } from "./bridgeClient.js";

type JsonObject = Record<string, unknown>;

const toolSchemaMap = {
  memory_add: {
    description: "Add a new memory item to ForgeMind.",
    schema: z.object({
      content: z.string().min(1),
      importance: z.enum(["critical", "important", "useful", "supplemental"]).optional(),
      agent: z.string().optional(),
      tags: z.array(z.string()).optional(),
      metadata: z.record(z.unknown()).optional(),
    }),
  },
  memory_list: {
    description: "List memories with optional filters.",
    schema: z.object({
      limit: z.number().int().positive().max(1000).optional(),
      importance: z.enum(["critical", "important", "useful", "supplemental"]).optional(),
      agent: z.string().optional(),
      tags: z.array(z.string()).optional(),
    }),
  },
  memory_search: {
    description: "Search memories by semantic similarity.",
    schema: z.object({
      query: z.string().min(1),
      top_k: z.number().int().positive().max(100).optional(),
    }),
  },
  context_generate: {
    description: "Generate an optimized context bundle for a task.",
    schema: z.object({
      task: z.string().min(1),
      agent: z.string().optional(),
      max_tokens: z.number().int().positive().max(200000).optional(),
      priority: z.number().int().min(1).max(10).optional(),
    }),
  },
  session_start: {
    description: "Start a ForgeMind session.",
    schema: z.object({
      agent: z.string().optional(),
    }),
  },
  session_end: {
    description: "End the active ForgeMind session.",
    schema: z.object({
      session_id: z.string().optional(),
      summary: z.string().optional(),
    }),
  },
  session_history: {
    description: "Get session history.",
    schema: z.object({
      agent: z.string().optional(),
      limit: z.number().int().positive().max(1000).optional(),
    }),
  },
  stats: {
    description: "Get ForgeMind stats.",
    schema: z.object({}).optional().default({}),
  },
  instructions_preview: {
    description: "Preview instruction file updates for selected agents.",
    schema: z.object({
      workspace: z.string().optional(),
      agents: z.array(z.string()).optional(),
    }),
  },
  instructions_apply: {
    description: "Apply instruction file updates for selected agents.",
    schema: z.object({
      workspace: z.string().optional(),
      agents: z.array(z.string()).optional(),
      backup: z.boolean().optional(),
    }),
  },
  instructions_rollback: {
    description: "Rollback instruction file updates from backups.",
    schema: z.object({
      workspace: z.string().optional(),
      agents: z.array(z.string()).optional(),
    }),
  },
} as const;

export type ToolName = keyof typeof toolSchemaMap;

export function getToolDefinitions() {
  return (Object.keys(toolSchemaMap) as ToolName[]).map((name) => {
    const definition = toolSchemaMap[name];
    return {
      name,
      description: definition.description,
      inputSchema: zodToJsonSchema(definition.schema),
    };
  });
}

function zodToJsonSchema(schema: z.ZodTypeAny): JsonObject {
  // Minimal conversion for this toolset (object/array/string/number/enum).
  // MCP clients need JSON Schema shape; this keeps adapter lightweight.
  if (schema instanceof z.ZodObject) {
    const shape = schema.shape;
    const properties: Record<string, unknown> = {};
    const required: string[] = [];

    for (const [key, value] of Object.entries(shape)) {
      const unwrapped = unwrapOptional(value as z.ZodTypeAny);
      properties[key] = zodToJsonSchema(unwrapped);
      if (!isOptional(value as z.ZodTypeAny)) {
        required.push(key);
      }
    }

    return {
      type: "object",
      properties,
      ...(required.length ? { required } : {}),
      additionalProperties: false,
    };
  }

  if (schema instanceof z.ZodArray) {
    return {
      type: "array",
      items: zodToJsonSchema(schema.element),
    };
  }

  if (schema instanceof z.ZodString) {
    return { type: "string" };
  }

  if (schema instanceof z.ZodNumber) {
    return { type: "number" };
  }

  if (schema instanceof z.ZodBoolean) {
    return { type: "boolean" };
  }

  if (schema instanceof z.ZodEnum) {
    return {
      type: "string",
      enum: schema.options,
    };
  }

  return { type: "object" };
}

function isOptional(schema: z.ZodTypeAny): boolean {
  return schema instanceof z.ZodOptional || schema instanceof z.ZodDefault;
}

function unwrapOptional(schema: z.ZodTypeAny): z.ZodTypeAny {
  if (schema instanceof z.ZodOptional || schema instanceof z.ZodDefault) {
    return unwrapOptional(schema._def.innerType as z.ZodTypeAny);
  }
  return schema;
}

export async function dispatchToolCall(
  bridge: BridgeClient,
  toolName: string,
  rawArgs: unknown
): Promise<JsonObject> {
  const def = toolSchemaMap[toolName as ToolName];
  if (!def) {
    throw new Error(`Unknown tool: ${toolName}`);
  }

  const args = def.schema.parse((rawArgs ?? {}) as JsonObject);
  const result = await bridge.invoke(toolName, args as JsonObject);
  return result;
}
