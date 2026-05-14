import { Server } from "@modelcontextprotocol/sdk/server/index.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import {
  CallToolRequestSchema,
  ListToolsRequestSchema,
} from "@modelcontextprotocol/sdk/types.js";
import { PythonBridgeClient, BridgeProcessError } from "./bridgeClient.js";
import { dispatchToolCall, getToolDefinitions } from "./toolHandlers.js";

const server = new Server(
  {
    name: "forgemind-mcp-server",
    version: "0.1.0",
  },
  {
    capabilities: {
      tools: {},
    },
  }
);

const bridge = new PythonBridgeClient();

server.setRequestHandler(ListToolsRequestSchema, async () => {
  return {
    tools: getToolDefinitions(),
  };
});

server.setRequestHandler(CallToolRequestSchema, async (request) => {
  const toolName = request.params.name;

  try {
    const result = await dispatchToolCall(bridge, toolName, request.params.arguments ?? {});
    return {
      content: [
        {
          type: "text",
          text: JSON.stringify(result, null, 2),
        },
      ],
    };
  } catch (error) {
    const message =
      error instanceof BridgeProcessError
        ? `[${error.code}] ${error.message}`
        : error instanceof Error
          ? error.message
          : "Unknown tool error";

    return {
      isError: true,
      content: [
        {
          type: "text",
          text: message,
        },
      ],
    };
  }
});

async function main() {
  const transport = new StdioServerTransport();
  await server.connect(transport);
}

main().catch(async (error) => {
  process.stderr.write(`Fatal MCP server error: ${String(error)}\n`);
  try {
    await bridge.close();
  } catch {
    // best effort
  }
  process.exit(1);
});

for (const signal of ["SIGINT", "SIGTERM"] as const) {
  process.on(signal, async () => {
    try {
      await bridge.close();
    } finally {
      process.exit(0);
    }
  });
}
