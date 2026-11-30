FROM explorer3-ros2-hub:jazzy
USER root
RUN apt-get update && apt-get install -y --no-install-recommends ros-jazzy-rviz2=14.1.24-1noble.20261106.031907 libgl1-mesa-dri=25.2.8-0ubuntu0.24.04.5 && dpkg-query -W > /opt/homebrain-rviz-package-versions.tsv && rm -rf /var/lib/apt/lists/*
ENV QT_X11_NO_MITSHM=1 LIBGL_ALWAYS_SOFTWARE=1 HOME=/tmp/homebrain-rviz ROS_LOG_DIR=/tmp/roslog ROS_DOMAIN_ID=73 ROS_LOCALHOST_ONLY=1
USER 1000:1000
CMD ["rviz2"]
