#!/usr/bin/env bash
ROOT_ENV_FILE="../.env"
USER_ENV_FILE=".env"

if [[ ! -f "$ROOT_ENV_FILE" ]]; then
    echo "Error: Root .env file is missing."
    exit 1
fi

if [[ ! -f "$USER_ENV_FILE" ]]; then
    echo "Error: User .env file is missing."
    exit 1
fi

# shellcheck source=/dev/null
source $ROOT_ENV_FILE
# shellcheck source=/dev/null
source $USER_ENV_FILE
# Get MongoDB container IP

if ! command -v yq &>/dev/null; then
    echo "Error: yq is not installed. Please install it first."
    echo "Install command: sudo wget https://github.com/mikefarah/yq/releases/latest/download/yq_linux_amd64 -O /usr/bin/yq && sudo chmod +x /usr/bin/yq"
    exit 1
fi
CONFIG_FILE="app-config.yaml"

# Check if config file exists
if [ ! -f "$CONFIG_FILE" ]; then
    echo "Error: Config file not found at $CONFIG_FILE"
    exit 1
fi

# Function to read yaml value
read_yaml() {
    local path=$1
    value=$(yq -r "$path" "$CONFIG_FILE")

    if [ "$value" = "null" ]; then
        echo "Error: Path $path not found in config file"
        return 1
    fi
    eval "echo \"$value\""
}

# Read database configurations with error handling
echo "Reading database configuration..."
host=$(read_yaml '.database.mongo.host')
external_port=$(read_yaml '.database.mongo.external_port')
username=$(read_yaml '.database.mongo.username')
password=$(read_yaml '.database.mongo.password')
db_name=$(read_yaml '.database.mongo.database')

get_mongo_container_ip() {
    local container_name=$host
    if ! docker ps --format '{{.Names}}' | grep "$container_name"; then
        echo "Error: MongoDB container '$container_name' is not running"
        exit 1
    fi

    local container_ip
    mongo_container_name="$(docker ps --format '{{.Names}}' | grep "${container_name}")"
    container_ip=$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "${mongo_container_name}")
    if [ -z "$container_ip" ]; then
        echo "Error: Could not get MongoDB container IP address"
        exit 1
    fi
    echo "Your MongoDB container ip: $container_ip"
}
mongo_container_ip=$(get_mongo_container_ip)
if [[ "${USER_MANAGER_FROM}" != "LOCAL" ]]; then
    echo "WARNING: USER_MANAGER is not set to 'LOCAL' in .env file"
    echo "Current setting: ${USER_MANAGER_FROM:-not set}"
    echo "MongoDB container IP: $mongo_container_ip"
    echo "Are you absolutely sure you want to run the migration? This will update the database schema."
    echo "This could affect other environments since USER_MANAGER is not set to 'LOCAL'."

    read -rp "Type 'yes' to continue: " confirmation
    if [ "$confirmation" != "yes" ]; then
        echo "Migration cancelled."
        exit 0
    fi

    echo "FINAL WARNING: This is a potentially dangerous operation!"
    echo "Target MongoDB IP: $mongo_container_ip"
    read -rp "Type 'yes' again to confirm: " confirmation
    if [ "$confirmation" != "yes" ]; then
        echo "Migration cancelled."
        exit 0
    fi
else
    echo "USER_MANAGER is set to 'LOCAL'. Proceeding with migration..."
    echo "This will update the database schema."
    echo "Target MongoDB IP: $mongo_container_ip"
    read -rp "Type 'yes' to continue: " confirmation
    if [ "$confirmation" != "yes" ]; then
        echo "Migration cancelled."
        exit 0
    fi
fi
mongo_uri="mongodb://$username:$password@localhost:$external_port/" # construct mongodb uri, only use the external port
echo "$mongo_uri"

# Run beanie migration
source .venv/bin/activate
echo "Confirm to run the migration command: "
# Print the command in red for visibility
echo -e "\e[1;31mbeanie migrate -uri \"$mongo_uri\" -db $db_name -p migration/add_twitter_client/ --no-use-transaction\e[0m"
printf "\n"
echo -e "\e[3;33mWARNING: This will update the database schema and may affect other environments\e[0m"
read -rp "Type 'yes' to continue: " confirmation
if [ "$confirmation" != "yes" ]; then
    echo "Migration cancelled."
    exit 0
fi

export PYTHONPATH=$PWD

echo "Running forward migration..."
beanie migrate -uri "$mongo_uri" -db "$db_name" -p migration/add_twitter_client/ --no-use-transaction
echo "Migration done. Please check the database to ensure the migration was successful."
echo "If you want to rollback the migration, you can run the following command:"
echo -e "\e[1;31mbeanie migrate -uri \"$mongo_uri\" -db $db_name -p migration/add_twitter_client/ --no-use-transaction --backward\e[0m"
