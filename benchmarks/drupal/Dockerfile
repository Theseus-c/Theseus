FROM drupal:11.1.6-apache

# Switch to root user to install packages
USER root

# Create coverage directory
RUN mkdir -p /var/www/html/coverage && chown -R www-data:www-data /var/www/html/coverage

# Copy coverage scripts
COPY coverage_sh/*.php /var/www/html/

RUN cat << 'EOF' > /var/www/html/start_coverage.php
<?php
xdebug_start_code_coverage();
function stop_coverage(){
    $coverage = xdebug_get_code_coverage();
    $timestamp = microtime(true);
    $microseconds = sprintf("%08d", ($timestamp - floor($timestamp)) * 100000000);
    file_put_contents(
        '/var/www/html/coverage/coverage-' .
        date('Y-m-d-H-i-s') . '-' . $microseconds . '.json',
        json_encode($coverage)
    );
    xdebug_stop_code_coverage();
}
register_shutdown_function('stop_coverage');
?>
EOF

# Install build dependencies, xdebug, and pcntl
RUN pecl install xdebug \
    && apt-get update \
    && apt-get install -y vim\
    && docker-php-ext-enable xdebug \
    && docker-php-ext-install pcntl

WORKDIR /var/www/html

# Configure PHP for xdebug coverage
RUN echo "xdebug.mode=coverage" >> /usr/local/etc/php/conf.d/docker-php-ext-xdebug.ini \
    && echo "xdebug.start_with_request=yes" >> /usr/local/etc/php/conf.d/docker-php-ext-xdebug.ini \
    && echo "auto_prepend_file=/var/www/html/start_coverage.php" >> /usr/local/etc/php/conf.d/docker-php-ext-xdebug.ini

# Set proper permissions
RUN chown -R www-data:www-data /var/www/html/*.php

EXPOSE 80