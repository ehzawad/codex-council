"use strict";
const http = require("node:http");
const { saveOrder } = require("./store");

const MAX_BODY = 256 * 1024;

async function readBody(req) {
  const chunks = [];
  let size = 0;
  for await (const chunk of req) {
    size += chunk.length;
    if (size > MAX_BODY) return null;
    chunks.push(chunk);
  }
  return Buffer.concat(chunks).toString("utf8");
}

function send(res, status, body) {
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
}

const server = http.createServer(async (req, res) => {
  if (req.method !== "POST" || req.url !== "/orders") return send(res, 404, { error: "not found" });
  const text = await readBody(req);
  if (text === null) return send(res, 413, { error: "body too large" });
  let order;
  try {
    order = JSON.parse(text);
  } catch {
    return send(res, 400, { error: "invalid JSON" });
  }
  const id = await saveOrder(order);
  send(res, 201, { id });
});

server.listen(8080);
