# Process 4: GNSS + Pure Pursuit. Based on odrive_gps_switch_pure_pursuit.py.
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    planner_package = 'pure_pursuit_planner'
    simulator_package = 'arcanain_simulator'
    odrive_package = 'odrive_ros2_control'
    judge_package = 'rtk_judge'
    lidar_dir = get_package_share_directory('sllidar_ros2')

    path_file_arg = DeclareLaunchArgument(
        'path_file',
        default_value=os.path.expanduser(
            '~/ros2_ws/src/path_smoother/path/tsukuba_path_2026_1206/tsukuba_1206_gnss_full_a.csv'
        ),
        description='CSV route for Process 4.',
    )

    lidar_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(lidar_dir, 'launch', 'sllidar_s2_launch.py')
        )
    )

    obstacle_detector = Node(
        package='sllidar_ros2',
        executable='perception_obstacle',
        name='perception_obstacle',
        output='screen',
    )

    dummy_node = Node(
        package='tf2_ros',
        executable='static_transform_publisher',
        output='screen',
        arguments=['0.0', '0.0', '0.0', '0.0', '0.0', '0.0', 'map', 'dummy_link']
    )

    odrive_ros2_control_node = Node(
        package=odrive_package,
        executable='control_odrive_and_odom_pub_gps',
        output="screen",
    )

    gnss_node = Node(
        package='gnss_preprocessing',
        executable='gnss_preprocessing',
        output='screen'
    )

    rtk_judge_node = Node(
        package=judge_package,
        executable='judge_rtk_status_origin',
        output="screen",
    )

    robot_description_file = os.path.join(
        get_package_share_directory(simulator_package), 'urdf', 'mobile_robot.urdf.xml'
    )
    with open(robot_description_file, encoding='utf-8') as file:
        robot_description = file.read()

    rviz_config_file = PathJoinSubstitution(
        [FindPackageShare(planner_package), 'rviz', 'pure_pursuit_planner.rviz']
    )

    rviz_node = Node(
        package="rviz2",
        executable="rviz2",
        name="rviz2",
        output="log",
        arguments=["-d", rviz_config_file],
    )

    robot_description_rviz_node = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        name='robot_state_publisher',
        output='both',
        parameters=[{'robot_description': robot_description}]
    )

    joint_state_publisher_rviz_node = Node(
        package='joint_state_publisher',
        executable='joint_state_publisher',
        name='joint_state_publisher',
        output='both',
        parameters=[{'joint_state_publisher': robot_description}]
    )

    pure_pursuit_planner_node = Node(
        package=planner_package,
        executable='pure_pursuit_planner',
        output='screen',
    )

    odometry_pub_node = Node(
        package=simulator_package,
        executable='odrive_gps_switch_pub',
        output="screen",
    )

    waypoint_pub_node = Node(
        package='path_smoother',
        executable='waypoint_publisher',
        output="screen",
        parameters=[{'path_file': LaunchConfiguration('path_file')}],
    )

    # decision_controller（別に起動されていて、process をまたいで動き続ける）の
    # 障害物での停止時間を無限にする。process 1〜3 では設定しないので 40 秒のまま。
    # ros2 param set は設定に失敗しても終了コード 0 を返すので、param get で値を確かめる。
    set_infinite_wait = ExecuteProcess(
        cmd=['bash', '-c',
             'for i in $(seq 1 30); do '
             'ros2 param set /decision_control_node obstacle_stop_duration .inf; '
             'if ros2 param get /decision_control_node obstacle_stop_duration 2>/dev/null | grep -q inf; then '
             'echo "[process_4] obstacle_stop_duration = inf"; exit 0; fi; '
             'sleep 1; done; '
             'echo "[process_4] ERROR: obstacle_stop_duration を inf にできませんでした" >&2; exit 1'],
        output='screen',
    )

    nodes = [
        path_file_arg,
        dummy_node,
        lidar_launch,
        obstacle_detector,
        rviz_node,
        robot_description_rviz_node,
        joint_state_publisher_rviz_node,
        gnss_node,
        odrive_ros2_control_node,
        rtk_judge_node,
        odometry_pub_node,
        waypoint_pub_node,
        pure_pursuit_planner_node,
        set_infinite_wait,  
    ]

    return LaunchDescription(nodes)
