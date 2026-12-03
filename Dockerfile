# open-admin 多阶段 Docker 构建
# 镜像内置 H2 数据库（文件模式），无需外部数据库，构建后即可一键运行：
#   docker build -t open-admin .
#   docker run -d -p 8888:8888 -v ./data:/data open-admin
# 数据（H2 数据库 / 上传文件 / 日志）均持久化在容器内 /data，请挂载数据卷。

FROM maven:3.9-eclipse-temurin-21 AS build-backend
WORKDIR /build

COPY pom.xml ./
RUN mvn dependency:go-offline -B -q

COPY src ./src
RUN mvn package -DskipTests -B -q

FROM node:24 AS build-frontend
WORKDIR /build

COPY web/package.json web/ ./
RUN npm install

COPY web/ ./
RUN npm run build

FROM eclipse-temurin:21-jre
WORKDIR /app

COPY --from=build-backend /build/target/*.jar app.jar
COPY --from=build-frontend /build/dist/ ./static/

RUN mkdir -p /data/db
VOLUME ["/data"]

# 时区与默认运行 profile（profile 作为可覆盖的默认值，避免写死在命令行参数里）
# 切换示例：docker run -e SPRING_PROFILES_ACTIVE=dev ...
ENV TZ=Asia/Shanghai \
    SPRING_PROFILES_ACTIVE=prod

EXPOSE 8888

ENTRYPOINT ["java","-Djava.security.egd=file:/dev/./urandom","-Duser.timezone=Asia/Shanghai","-jar","/app/app.jar"]