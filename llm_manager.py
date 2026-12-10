import json
import os
import logging
import asyncio

import httpx
import time
from openai import OpenAI, AsyncOpenAI

class LLMManager:
    def __init__(self, api_key, base_url, model_name):
        self.api_key = api_key
        self.base_url = base_url
        self.model_name = model_name
        self.long_timeout_client = httpx.Client(timeout=180)
        self.long_timeout_async_client = httpx.AsyncClient(timeout=180)
        self.client = OpenAI(api_key=api_key, base_url=base_url, timeout=180, http_client=self.long_timeout_client)
        self.async_client = AsyncOpenAI(api_key=api_key, base_url=base_url, timeout=180, http_client=self.long_timeout_async_client)
        self.app_name = os.getenv("APP_NAME", "Test")
        self.RESULT_DIR = os.path.join(os.getcwd(), "results")
        self.app_result_path = os.path.join(self.RESULT_DIR, self.app_name)
        self.prompt_cache = {}
        self.resource_dependency_prompt = {}
        self.after_resource_operation_prompt = {}
        self.semantically_important_parameter_prompt = {}
        self.cycle_resolution_prompt = {}

    def dump_prompt_cache(self):
        self.prompt_cache['after_resource_operation_prompt'] = self.after_resource_operation_prompt
        self.prompt_cache['resource_dependency_prompt'] = self.resource_dependency_prompt
        self.prompt_cache['semantically_important_parameter_prompt'] = self.semantically_important_parameter_prompt
        self.prompt_cache['cycle_resolution_prompt'] = self.cycle_resolution_prompt

        filename = os.path.join(self.app_result_path, self.model_name + "_prompt_cache.json")
        with open(filename, 'w') as f:
            json.dump(self.prompt_cache, f, indent=4)

    def identify_semantically_important_parameter(self, prompt):
        system_prompt = """We are analyzing whether a parameter in a web URL is semantically important or not.
               
            Definition:
            - A parameter is semantically important if changing its value alters the system behavior, triggers different logic, or reaches new parts of the application code.
            - A parameter is semantically unimportant if changing its value does not lead to a different feature page, new retrieval result, or any additional code coverage during execution.
            
            In making this decision, consider both:
            - the semantics of the parameter name (e.g., action, page, sort)
            - the semantics of the parameter value, especially when it is an identifier, UUID, or numeric ID (e.g., id=1, token=abc123, uuid=af3…). Such values often indicate references to data objects and typically do not change the operation being performed.
            
            You will be given a URL, a parameter name, and observed distinct values for that parameter. Your task is to determine whether the parameter is semantically important or not.
            
            Answer using this JSON format only:
            {"semantically important": true} or {"semantically important": false}
            
            Examples:
            
            URL: http://example.com/item?id=1
            Parameter Name: id
            Parameter Values: 1, 2
            Answer: {"semantically important": false}
            
            URL: http://example.com/user?action=edit
            Parameter Name: action
            Parameter Values: edit, view
            Answer: {"semantically important": true}
            
            URL: http://site.com/view?user_token=abc123
            Parameter Name: user_token
            Parameter Values: abc123, def456
            Answer: {"semantically important": false}
            """
        conversation = [{'role': 'system', 'content': system_prompt}, {'role': 'user', 'content': prompt}]

        try:
            try:
                response = self.client.chat.completions.create(
                    model=self.model_name,
                    messages=conversation,
                    response_format={
                        'type': 'json_object'
                    }
                )
            except Exception as e:
                error_msg = str(e)
                if "429" in error_msg or "Please wait for 1 minute before trying again" in error_msg:
                    logging.error("Rate limit exceeded: " + error_msg)
                    time.sleep(60)
                    response = None
                else:
                    logging.error("LLM API error: " + error_msg)
                    response = None

            if response is not None:
                answer = response.choices[0].message.content
            else:
                answer = "{}"
            try:
                answer = json.loads(answer)
                if answer == {}:
                    logging.warning("Failed to identify semantically important parameter: " + str(answer))
                elif not 'semantically important' in answer:
                    logging.error("Failed to identify semantically important parameter: " + str(answer))
                    answer = {}
            except:
                logging.error("Failed to parse response: " + str(answer))
                answer = {}
        except Exception as e:
            logging.error(f"Failed to generate response: {str(e)}")
            answer = {}
        if answer != {}:
            self.semantically_important_parameter_prompt[prompt] = answer
        return answer

    async def identify_resource_dependency_relationship_async(self, prompt):
        system_prompt = """You are a penetration testing expert. Given two resources in a web application — Resource A (candidate parent) and Resource B (candidate child) — determine whether Resource B depends on Resource A in a parent-child relationship.
            A directional dependency (Resource B depends on Resource A) means that child Resource B belongs to or relies on parent Resource A, such that deleting Resource A would remove, disable, or invalidate operations on Resource B (note: if Resource A and Resource B actually refer to the exact same underlying resource entity under slightly different names, deleting Resource A also removes Resource B, so return true as well).
            - Return true ONLY if deleting Resource A would remove, disable, or invalidate Resource B (i.e., A is the parent of B, or A and B refer to the same underlying entity).
            - If Resource A is a child of Resource B (so deleting A does NOT remove B), or if the two resources are independent, return false.
            User will provide Resource A and Resource B along with real-world web contexts captured from the application interface to support your assessment.
            
            Respond only with a single line in the following JSON format:  
            {"parent-child relationship": true}  
            or  
            {"parent-child relationship": false}
            
            Here are a few examples:
            
            Example 1:  
            Resource A (Candidate Parent): post  
            Resource B (Candidate Child): comment  
            {"parent-child relationship": true}
            
            Example 2:  
            Resource A (Candidate Parent): comment  
            Resource B (Candidate Child): post  
            {"parent-child relationship": false}
            
            Example 3:  
            Resource A (Candidate Parent): product  
            Resource B (Candidate Child): post  
            {"parent-child relationship": false}
            """

        conversation = [{'role':'system', 'content': system_prompt}, {'role': 'user', 'content': prompt}]

        try:
            try:
                response = await self.async_client.chat.completions.create(
                    model=self.model_name,
                    messages=conversation,
                    response_format={
                        'type': 'json_object'
                    }
                )
            except Exception as e:
                error_msg = str(e)
                if "429" in error_msg or "Please wait for 1 minute before trying again" in error_msg:
                    logging.error("Rate limit exceeded: " + error_msg)
                    await asyncio.sleep(60)
                    response = None
                else:
                    logging.error("LLM API error: " + error_msg)
                    response = None

            if response is not None:
                answer = response.choices[0].message.content
            else:
                answer = "{}"
            try:
                answer = json.loads(answer)
                if answer == {}:
                    logging.warning("Failed to identify resource parent-child relationship: " + str(answer))
                elif not'parent-child relationship' in answer:
                    logging.error("Failed to identify resource parent-child relationship: " + str(answer))
                    answer = {}
            except:
                logging.error("Failed to parse response: " + str(answer))
                answer = {}
        except Exception as e:
            logging.error(f"Failed to generate response: {str(e)}")
            answer = {}
        if answer != {}:
            self.resource_dependency_prompt[prompt] = answer
        return answer

    async def resolve_dependency_cycle_async(self, prompt):
        system_prompt = """You are a penetration testing expert maintaining a Directed Acyclic Graph (DAG) of web application resource dependencies for crawler scheduling.
            A cycle has been detected among inter-resource dependencies. Each directed dependency edge `child -> parent` indicates that `child` was inferred to depend on `parent` (so `child` operations must finish before `parent` is deleted).

            Cycles typically arise for one of two reasons:
            1. Synonym / Duplicate Entities ("merge"): Two or more resource names in the cycle actually refer to the same underlying resource entity (e.g., "post" and "blog post"). They should be merged into a single canonical resource name.
            2. Invalid Dependency Edge ("break"): The resources are distinct entities, and one of the inferred dependency edges `child -> parent` in the cycle is semantically incorrect and should be removed to break the cycle.

            Analyze the resources, their web contexts, and the dependency edges forming the cycle, then choose the best strategy to break the cycle:
            - Choose "merge" if two or more resources in the cycle represent the same resource entity:
              {"strategy": "merge", "canonical_resource": "<resource_name>", "resources_to_merge": ["<res_1>", "<res_2>"]}
            - Choose "break" if the resources are distinct entities and an edge in the cycle is invalid:
              {"strategy": "break", "invalid_edge": {"child": "<child_resource>", "parent": "<parent_resource>"}}

            Respond in valid JSON format only.
            """

        conversation = [{'role': 'system', 'content': system_prompt}, {'role': 'user', 'content': prompt}]

        try:
            try:
                response = await self.async_client.chat.completions.create(
                    model=self.model_name,
                    messages=conversation,
                    response_format={
                        'type': 'json_object'
                    }
                )
            except Exception as e:
                error_msg = str(e)
                if "429" in error_msg or "Please wait for 1 minute before trying again" in error_msg:
                    logging.error("Rate limit exceeded: " + error_msg)
                    await asyncio.sleep(60)
                    response = None
                else:
                    logging.error("LLM API error: " + error_msg)
                    response = None

            if response is not None:
                answer = response.choices[0].message.content
            else:
                answer = "{}"
            try:
                answer = json.loads(answer)
                if answer == {}:
                    logging.warning("Failed to resolve dependency cycle: " + str(answer))
                elif "strategy" not in answer:
                    logging.error("Invalid cycle resolution format: " + str(answer))
                    answer = {}
            except Exception:
                logging.error("Failed to parse cycle resolution response: " + str(answer))
                answer = {}
        except Exception as e:
            logging.error(f"Failed to generate cycle resolution response: {str(e)}")
            answer = {}
        if answer != {}:
            self.cycle_resolution_prompt[prompt] = answer
        return answer

    def identify_resource_operation_after_request(self, purpose, prompt, app_name=""):
        effective_app_name = app_name or os.getenv("APP_NAME", "")
        app_desc = f" named {effective_app_name}" if effective_app_name else ""
        purpose_desc = f" The purpose of this application is: {purpose}." if purpose else ""

        system_prompt_template = """You are a penetration testing expert. Below is a description of a web application{app_desc} that you 
            need to analyze.{purpose_desc}
            
            Previously, user asked you to analyze the semantic meaning of a request action based only on limited context — specifically, the frontend context information *before* the request action was executed. Based on that, an initial analysis result was produced.
            
            Now, user has collected additional information *after executing the request*, including:
            1. Differences in the frontend page state before and after the request.
            2. The full request and response network traffic data.
            3. The previously inferred analysis result before execution.
            
            Your tasks are as follows:
            1. Determine whether the **previously inferred result** is correct based on the full context (page differences + traffic data).
            2. If it is **not correct**, please refine the result and give the corrected one. That is, identify the concrete operation performed on which resource and categorize its optype into one of: create, read, update, delete, or unknown.
            3. Regardless of whether the original result is correct or not, determine the execution state (`exec state`) indicating whether the **request action was successfully executed** ("success" or "fail").
            
            ### Success Criteria
            A request action is considered successful ("success") if:
            - The frontend page differences after the request action reflect the expected changes (e.g., a new item appears, an item is deleted, content or form is loaded/updated), or the response confirms completion.
            - The response data does not contain error messages or failure indicators.
            - The HTTP status code is appropriate (e.g., 200, 201, 204, 302 for success; 4xx/5xx indicates failure).
            
            If the request action failed (e.g., due to an error message in the response, an unexpected status code, or no expected effect), `exec state` should be "fail".
            
            ### Resource Name Formatting
            Ensure that resource names are formatted as meaningful words or phrases with spaces separating words. Avoid special characters or concatenated terms. Additionally, consider whether the request applies to **a specific resource** (singular) or **a category of resources** (plural), and format accordingly.
            
            Please answer in the following JSON format:
            {{"resource": "resource type", "operation": "action", "optype": "create/read/update/delete/unknown", "exec state": "success" or "fail"}}.
            
            For example, if the request action is about deleting an order and it was successfully executed, the answer should be:
            {{"resource": "order", "operation": "delete", "optype": "delete", "exec state": "success"}}.
            If the request action failed, the answer should be:
            {{"resource": "order", "operation": "delete", "optype": "delete", "exec state": "fail"}}.
            
            If a request action was initially inferred as "edit" on "post" but full context showed it only loaded the edit form without modifying the resource, the refined response should be:
            {{"resource": "post", "operation": "load edit form", "optype": "read", "exec state": "success"}}.
            
            Now, please analyze the provided information and determine the resource, operation, optype, and exec state.
            
            If you are unable to determine the operation or resource, please return {{}}
            or {{"resource": "unknown", "operation": "unknown", "optype": "unknown", "exec state": "fail"}}.
            """

        system_prompt = system_prompt_template.format(app_desc=app_desc, purpose_desc=purpose_desc)

        conversation = [{'role': 'system', 'content': system_prompt}, {'role': 'user', 'content': prompt}]

        try:
            try:
                response = self.client.chat.completions.create(
                    model=self.model_name,
                    messages=conversation,
                    response_format={
                        'type': 'json_object'
                    }
                )
            except Exception as e:
                error_msg = str(e)
                if "429" in error_msg or "Please wait for 1 minute before trying again" in error_msg:
                    logging.error("Rate limit exceeded: " + error_msg)
                    time.sleep(60)
                    response = None
                else:
                    logging.error("LLM API error: " + error_msg)
                    response = None

            if response is not None:
                answer = response.choices[0].message.content
            else:
                answer = "{}"

            try:
                answer = json.loads(answer)
                if answer == {}:
                    logging.warning("Failed to identify resource operation: " + str(answer))
                elif not ('operation' in answer and 'resource' in answer and 'optype' in answer and 'exec state' in answer):
                    logging.error("Failed to generate resource operation: " + str(answer))
                    answer = {}
                else:
                    raw_state = answer['exec state']
                    if isinstance(raw_state, bool):
                        answer['exec state'] = "success" if raw_state else "fail"
                    else:
                        norm_state = str(raw_state).strip().lower()
                        answer['exec state'] = "success" if norm_state in ("success", "succeeded", "true", "yes", "1") else "fail"
                    if answer['operation'] == "unknown" or answer['resource'] == "unknown":
                        logging.warning("Unknown resource operation: " + str(answer))
                        answer = {}
            except Exception:
                logging.error("Failed to parse response: " + str(answer))
                answer = {}
        except Exception as e:
            logging.error(f"Failed to generate response: {str(e)}")
            answer = {}
        if answer != {}:
            self.after_resource_operation_prompt[prompt] = dict(answer)
        return answer
