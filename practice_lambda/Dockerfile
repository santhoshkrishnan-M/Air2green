FROM public.ecr.aws/lambda/python:3.12

COPY practice_lambda/requirements.txt ${LAMBDA_TASK_ROOT}/
RUN pip install --no-cache-dir -r ${LAMBDA_TASK_ROOT}/requirements.txt

COPY air2green/ ${LAMBDA_TASK_ROOT}/air2green/
COPY practice_lambda/handlers.py ${LAMBDA_TASK_ROOT}/handlers.py

CMD ["handlers.api_handler"]
