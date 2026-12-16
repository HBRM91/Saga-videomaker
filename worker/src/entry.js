import { FILES } from './files.generated.js';
import { makeHandler } from './handler.js';

const handle = makeHandler({ files: FILES });
export default { fetch: (request, env) => handle(request, env) };
