FROM python@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
COPY infra/lr8/analyzer/requirements.txt /tools/requirements.txt
RUN pip install --no-cache-dir --require-hashes -r /tools/requirements.txt
COPY ci/run_sql_analysis.py infra/lr8/schema_tools.py /tools/
USER 10001:10001
ENTRYPOINT ["python", "/tools/run_sql_analysis.py"]
