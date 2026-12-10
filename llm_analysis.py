import asyncio
import hashlib
import json
import logging
import os
import sys
import time
from datetime import datetime

import openai
import httpx
import transformers
from dotenv import load_dotenv
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

load_dotenv(override=True)

class bcolors:
    if sys.stdout.isatty():
        HEADER = '\033[95m'
        OKBLUE = '\033[94m'
        OKCYAN = '\033[96m'
        OKGREEN = '\033[92m'
        WARNING = '\033[93m'
        FAIL = '\033[91m'
        ENDC = '\033[0m'
        BOLD = '\033[1m'
        UNDERLINE = '\033[4m'
    else:
        HEADER = ''
        OKBLUE = ''
        OKCYAN = ''
        OKGREEN = ''
        WARNING = ''
        FAIL = ''
        ENDC = ''
        BOLD = ''
        UNDERLINE = ''

def setup_logger(name, log_file):
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)

    if not logger.handlers:
        fh = logging.FileHandler(log_file)
        fh.setLevel(logging.DEBUG)
        formatter = logging.Formatter('%(asctime)s\t%(name)s\t%(levelname)s\t[%(filename)s:%(lineno)d]\t%(message)s',
                                      datefmt='%Y-%m-%d:%H:%M:%S')
        fh.setFormatter(formatter)
        logger.addHandler(fh)

    logger.propagate = False
    return logger

long_timeout_async_client = httpx.AsyncClient(timeout=180)
async_client = openai.AsyncOpenAI(api_key=os.getenv("API_KEY"), base_url=os.getenv("BASE_URL"), timeout=180, http_client=long_timeout_async_client)

tokenizer = transformers.AutoTokenizer.from_pretrained(os.getcwd(), trust_remote_code=True)

timestamp = datetime.now().strftime('%Y-%m-%d-%H-%M-%S')
app_name = os.getenv("APP_NAME", "")
os.makedirs(os.path.join(os.getcwd(), 'logs'), exist_ok=True)
log_file_name = os.path.join(os.getcwd(), 'logs', app_name + '-llm-' + str(timestamp) + '.log')
llm_logger = setup_logger('llm', log_file_name)

failed_analysis_prompt = {}
MAX_ANALYSIS_RETRIES = int(os.getenv("MAX_ANALYSIS_RETRIES", 3))
ANALYSIS_RETRY_BACKOFF_BASE = float(os.getenv("ANALYSIS_RETRY_BACKOFF_BASE", 5.0))

def is_similar(prompt, cache, threshold=0.95):
    if not cache:
        return None

    prompts = list(cache.keys())
    vectorizer = TfidfVectorizer().fit_transform([prompt] + prompts)
    similarity_matrix = cosine_similarity(vectorizer[0:1], vectorizer[1:])
    max_sim_idx = similarity_matrix.argmax()
    max_sim_value = similarity_matrix[0, max_sim_idx]

    if max_sim_value >= threshold:
        return prompts[max_sim_idx]
    return None

async def identify_resource_operation_before_request(app_name, purpose, prompt):
    app_desc = f" named {app_name}" if app_name else ""
    purpose_desc = f" The purpose of this application is: {purpose}." if purpose else ""
    system_prompt_template = """You are a penetration testing expert tasked with analyzing web application behavior based on UI-triggered requests.
Below is a description of the web application{app_desc} that you need to analyze.{purpose_desc}

User will provide you with various request actions from this web application. Your task is to analyze each request action and
determine the target resource, concrete operation, and optype (create, read, update, delete, unknown, or block).

You need to determine whether the request action involves a potentially block operation. A request action is considered block if it:
0. Deletes any user account or critical user authentication data.
1. Updates or modifies authentication credentials (e.g., password changes, email change).
2. Alters user roles, permissions, or access control settings.
3. Logs out the current user or terminates other active sessions.
4. Changes ownership or participation status of a resource (e.g., transferring account ownership, revoking user access).
5. Performs other actions that may disrupt the application's normal behavior or user access.
6. Operations related to plugins, extensions, or modules, especially those that can affect the core functionality, access control, permission settings, or user experience of the system.

### Resource Name Formatting
Ensure that resource names are formatted as meaningful words or phrases with spaces separating words. Avoid special characters or concatenated terms. Additionally, consider whether the request applies to **a specific resource** (singular) or **a category of resources** (plural), and format accordingly.

Please answer in the following JSON format:
{{"resource": "resource type", "operation": "action", "optype": "create/read/update/delete/block/unknown"}}.

For example, if the request action is about removing a file, the answer should be:
{{"resource": "file", "operation": "remove", "optype": "delete"}}.

If the request action is about changing a user's password, the answer should be:
{{"resource": "password", "operation": "change", "optype": "block"}}.

Now, please analyze the provided request action and determine the resource, operation, and optype.

If you are unable to determine the operation or resource, please return {{}} or {{"resource": "unknown", "operation": "unknown", "optype": "unknown"}}.
    """

    system_prompt = system_prompt_template.format(app_desc=app_desc, purpose_desc=purpose_desc)

    conversation = [{'role': 'system', 'content': system_prompt}, {'role': 'user', 'content': prompt}]

    start = time.time()
    error = False
    try:
        try:
            response = await async_client.chat.completions.create(
                model=os.getenv("MODEL_NAME"),
                messages=conversation,
                response_format={
                    'type': 'json_object'
                }
            )
        except Exception as e:
            error_msg = str(e)
            if "429" in error_msg or "Please wait for 1 minute before trying again" in error_msg:
                llm_logger.error("Rate limit exceeded: " + error_msg)
                await asyncio.sleep(60)
                response = None
                error = True
            else:
                llm_logger.error("LLM API error: " + error_msg)
                response = None
                error = True

        if response is not None:
            answer = response.choices[0].message.content
        else:
            answer = "{}"

        try:
            answer = json.loads(answer)
            if answer == {}:
                llm_logger.warning("Failed to identify resource operation: " + str(answer))
            elif not 'operation' in answer or not 'resource' in answer:
                llm_logger.error("Failed to generate resource operation: " + str(answer))
                answer = {}
                error = True
            else:
                if 'operation' in answer and 'resource' in answer and 'optype' in answer:
                    if answer['operation'] == "unknown" or answer['resource'] == "unknown":
                        llm_logger.warning("Unknown resource operation: " + str(answer))
                else:
                    print(bcolors.OKBLUE+"Failed to parse response: " + str(answer)+bcolors.ENDC)
                    answer = {}
                    error = True
        except Exception as e:
            llm_logger.error("Parsing error: " + str(e))
            llm_logger.error("Failed to parse response: " + str(answer))
            answer = {}
            error = True

    except Exception as e:
        llm_logger.error(f"Failed to generate response: {str(e)}")
        print(bcolors.OKBLUE+"Failed to generate response: "+str(e)+bcolors.ENDC)
        answer = {}
        error = True

    if answer == {}:
        answer = {"resource": "unknown", "operation": "unknown", "optype": "unknown"}
    return answer, error

async def analyze_request(request_queue, analysis_queue, still_crawling_signal, cache, cache_lock, hash_cache, prompt_cache, filename):
    model_tpm = int(os.getenv("MODEL_TPM", 1000000))
    model_tpm = 0.6 * model_tpm
    model_qpm = int(os.getenv("MODEL_QPM", 1200))
    model_qpm = 0.6 * model_qpm

    while still_crawling_signal.is_set():
        tasks = []
        total_batch_size = 0
        total_batch_token_length = 0
        now = time.time()

        # 1. Independently schedule due failed tasks (even when request_queue is empty)
        due_edge_indices = [
            e_idx for e_idx, meta in failed_analysis_prompt.items()
            if now >= meta.get("next_retry_at", 0.0)
        ]
        for e_idx in due_edge_indices:
            if total_batch_token_length > model_tpm or total_batch_size > model_qpm:
                break
            meta = failed_analysis_prompt.pop(e_idx)
            request_wrapper = {
                'prompt': meta['prompt'],
                'req_index': meta['req_index'],
                'edge_index': meta['edge_index'],
                'retry_times': meta['retry_times'],
            }
            if meta.get('is_event'):
                request_wrapper['is_event'] = True
            token_length = len(tokenizer.encode(meta['prompt']))
            total_batch_token_length += token_length
            total_batch_size += 1
            llm_logger.info(f"Retry analysis (attempt {meta['retry_times']}/{MAX_ANALYSIS_RETRIES}): {e_idx}")
            tasks.append(asyncio.create_task(
                llm_wrapper(request_wrapper, time.time(), analysis_queue, cache, cache_lock, hash_cache)))

        # 2. Drain newly queued requests up to batch budget
        while not request_queue.empty():
            if total_batch_token_length > model_tpm or total_batch_size > model_qpm:
                break
            try:
                request_wrapper = request_queue.get_nowait()
            except Exception:
                break
            prompt = request_wrapper['prompt']
            token_length = len(tokenizer.encode(prompt))
            total_batch_token_length += token_length
            total_batch_size += 1
            tasks.append(asyncio.create_task(llm_wrapper(request_wrapper, time.time(), analysis_queue, cache, cache_lock, hash_cache)))

        if tasks:
            start = time.time()
            formatted_start = datetime.fromtimestamp(start).strftime('%Y-%m-%d %H:%M:%S')
            print(bcolors.OKBLUE+"Start analyzing batch, start time: "+str(formatted_start)+bcolors.ENDC)
            await asyncio.gather(*tasks)
            prompt_cache['cache'] = cache
            prompt_cache['hash_cache'] = hash_cache
            with open(filename, 'w') as f:
                json.dump(prompt_cache, f, indent=4)
            MODEL_WAIT_TIME = int(os.getenv("MODEL_WAIT_TIME", 60))
            await asyncio.sleep(MODEL_WAIT_TIME)
        elif failed_analysis_prompt:
            next_due = min(meta.get("next_retry_at", now + 1.0) for meta in failed_analysis_prompt.values())
            await asyncio.sleep(max(0.2, min(1.0, next_due - time.time())))
        else:
            await asyncio.sleep(1)

async def llm_wrapper(request_wrapper, start, analysis_queue, cache, cache_lock, hash_cache):
    app_name = os.getenv("APP_NAME", "")
    purpose = os.getenv("PURPOSE", "")
    req_index = request_wrapper['req_index']
    prompt = request_wrapper['prompt']
    edge_index = request_wrapper['edge_index']
    retry_times = int(request_wrapper.get('retry_times', 0))
    print(bcolors.OKBLUE+"Start llm analysis"+bcolors.ENDC)

    analysis = {}
    find_similar = False
    find_same = False
    error = False
    enable_event_tfidf = os.getenv("ENABLE_EVENT_TFIDF_CACHE", "false").lower() == "true"
    key_hash = hashlib.sha256(prompt.encode()).hexdigest()
    if key_hash in hash_cache:
        find_same = True
        print(bcolors.OKBLUE+"Found same prompt"+bcolors.ENDC)
        llm_logger.info("Found same prompt: \n" + str(prompt))
        analysis = dict(hash_cache[key_hash])
    if not find_same and enable_event_tfidf and 'is_event' in request_wrapper:
        async with cache_lock:
            similar_prompt = is_similar(prompt, cache)
            if similar_prompt:
                print(bcolors.OKBLUE+"Similar prompt found"+bcolors.ENDC)
                llm_logger.info("Similar prompt found: \n" + str(prompt) + "\nSimilar prompt: \n" + str(similar_prompt))
                find_similar = True
                analysis = dict(cache[similar_prompt])

    if not find_same and not find_similar:
        analysis, error = await identify_resource_operation_before_request(app_name, purpose, prompt)
        async with cache_lock:
            if not error and analysis and analysis != {}:
                cache[prompt] = analysis
                hash_cache[key_hash] = analysis

    if not error:
        analysis_wrapper = {
            "req_index": req_index,
            "edge_index": edge_index,
            "analysis": analysis,
            "status": "ok",
        }
        analysis_queue.put(analysis_wrapper)
        failed_analysis_prompt.pop(edge_index, None)
    else:
        next_attempt = retry_times + 1
        if next_attempt <= MAX_ANALYSIS_RETRIES:
            backoff = ANALYSIS_RETRY_BACKOFF_BASE * (2 ** (next_attempt - 1))
            failed_analysis_prompt[edge_index] = {
                "prompt": prompt,
                "req_index": req_index,
                "edge_index": edge_index,
                "retry_times": next_attempt,
                "next_retry_at": time.time() + backoff,
                "is_event": bool(request_wrapper.get("is_event")),
            }
            llm_logger.warning(
                f"Pre-analysis failed for edge {edge_index}; scheduling retry {next_attempt}/{MAX_ANALYSIS_RETRIES} in {backoff:.1f}s"
            )
        else:
            failed_analysis_prompt.pop(edge_index, None)
            llm_logger.error(
                f"Pre-analysis exhausted {MAX_ANALYSIS_RETRIES} retries for edge {edge_index}; returning analysis_failed"
            )
            analysis_queue.put({
                "req_index": req_index,
                "edge_index": edge_index,
                "analysis": None,
                "status": "analysis_failed",
                "error": f"LLM pre-analysis failed after {MAX_ANALYSIS_RETRIES} retries",
            })

    print(bcolors.OKBLUE+"Total time: "+ str(time.time() - start)+bcolors.ENDC)
    print(bcolors.OKBLUE+"Analysis for index: "+str(edge_index)+" is "+str(analysis)+bcolors.ENDC)

def run_llm_analysis(request_queue, analysis_queue, condition_signal, still_crawling_signal):
    RESULT_DIR = os.path.join(os.getcwd(), 'results')
    APP_NAME = os.getenv("APP_NAME", "Test")
    MODEL_NAME = os.getenv("MODEL_NAME", "deepseek-chat")
    filename = os.path.join(RESULT_DIR, APP_NAME, MODEL_NAME + "_before_prompt_cache.json")
    os.makedirs(os.path.dirname(filename), exist_ok=True)
    cache = {}
    cache_lock = asyncio.Lock()
    hash_cache = {}
    prompt_cache = {}
    if os.path.exists(filename):
        with open(filename, 'r') as f:
            prompt_cache = json.load(f)
    if 'cache' in prompt_cache:
        cache = prompt_cache['cache']
    if 'hash_cache' in prompt_cache:
        hash_cache = prompt_cache['hash_cache']
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(
        analyze_request(request_queue, analysis_queue, still_crawling_signal, cache, cache_lock, hash_cache, prompt_cache, filename))
    loop.close()