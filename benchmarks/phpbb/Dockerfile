FROM php:8.2-apache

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
    && apt-get -y --no-install-recommends install vim unzip wait-for-it libfreetype6-dev libjpeg62-turbo-dev libpng-dev libzip-dev libcurl3-dev libwebp-dev libicu-dev \
    && docker-php-ext-configure gd --with-freetype --with-jpeg --with-webp \
    && docker-php-ext-install mysqli pdo pdo_mysql pcntl gd intl zip curl \
    && docker-php-ext-enable xdebug mysqli pdo pdo_mysql pcntl gd zip intl curl \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /var/www/html

RUN curl -L -o phpbb.zip https://download.phpbb.com/pub/release/3.3/3.3.15/phpBB-3.3.15.zip && \
    unzip phpbb.zip && \
    rm phpbb.zip && \
    mv phpBB3 phpbb && \
    chown -R www-data:www-data . && \
	chmod -R 777 .

# Configure PHP for xdebug coverage
RUN echo "xdebug.mode=coverage" >> /usr/local/etc/php/conf.d/docker-php-ext-xdebug.ini \
    && echo "xdebug.start_with_request=yes" >> /usr/local/etc/php/conf.d/docker-php-ext-xdebug.ini \
    && echo "auto_prepend_file=/var/www/html/start_coverage.php" >> /usr/local/etc/php/conf.d/docker-php-ext-xdebug.ini

# Set proper permissions
RUN chown -R www-data:www-data /var/www/html/*.php

RUN a2enmod rewrite

EXPOSE 80

CMD ["apache2-foreground"]